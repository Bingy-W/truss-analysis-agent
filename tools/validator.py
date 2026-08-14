"""
结果验证器：验证杆系结构分析结果的正确性
"""
import json
import math
import re
from json import JSONDecodeError
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from tools.stiffness import load_vector, rebuild_stiffness
from tools.mixed_fem import DOF_LABELS as MIXED_DOF_LABELS, solve_structural_model


RESULT_MARKER = "STRUCTURE_RESULT_JSON:"
LEGACY_RESULT_MARKER = "TRUSS_RESULT_JSON:"
DEFAULT_TOLERANCE = 1e-6
ENERGY_EPSILON = 1e-10
ENERGY_RELATIVE_TOLERANCE = 1e-3


def validate_results(parsed_problem: Dict[str, Any], execution_result: Dict[str, Any]) -> Dict[str, Any]:
    """
    验证计算结果。

    生成代码必须在普通文本输出之外打印一段结构化结果：
    STRUCTURE_RESULT_JSON:{...}

    为兼容旧版本，仍接受 TRUSS_RESULT_JSON:{...} 前缀。
    """
    if not execution_result.get("success", True):
        return {
            "passed": False,
            "error_type": execution_result.get("error_type", "runtime_error"),
            "feedback": f"代码执行失败: {execution_result.get('error', 'Unknown error')}",
            "checks": {"execution_success": False},
        }

    stdout = execution_result.get("stdout", "")

    if not stdout or len(stdout.strip()) < 10:
        return {
            "passed": False,
            "error_type": "missing_output",
            "feedback": "代码执行没有产生预期的输出结果",
            "checks": {"execution_success": True, "stdout_present": False},
        }

    if re.search(r"(?i)\b(nan|inf)\b", stdout):
        return {
            "passed": False,
            "error_type": "non_finite_result",
            "feedback": "计算结果中包含NaN或Inf值，可能存在数值计算问题",
            "checks": {"execution_success": True, "stdout_present": True, "finite_numbers": False},
        }

    try:
        result_data = execution_result.get("structured_result") or extract_structured_result(stdout)
        structure_type = _structure_type(parsed_problem)
        if structure_type == "space_beam_plate":
            return _validate_mixed_results(parsed_problem, result_data)
        nodes = _node_map(parsed_problem)
        members = _member_map(parsed_problem, nodes)
        loads = _loads_by_node(parsed_problem, nodes)
        node_displacements = _node_displacement_map(result_data, nodes, structure_type)
        member_forces = _member_force_map(result_data, members) if structure_type == "plane_truss" else {}
        element_end_forces = _element_end_force_map(result_data, members) if structure_type == "plane_frame" else {}
        reactions = _reaction_map(result_data, nodes)
        missing_support_reactions = _missing_support_reactions(parsed_problem, result_data, nodes)
        tolerance = _result_tolerance(result_data)
    except ValueError as exc:
        return {
            "passed": False,
            "error_type": _classify_validation_message(str(exc)),
            "feedback": str(exc),
            "checks": {
                "execution_success": True,
                "stdout_present": True,
                "finite_numbers": True,
                "structured_result": False,
            },
        }

    if structure_type == "plane_truss":
        node_balance, node_errors = _check_node_balance(
            nodes=nodes,
            members=members,
            loads=loads,
            member_forces=member_forces,
            reactions=reactions,
            tolerance=tolerance,
        )
    else:
        node_balance, node_errors = _check_frame_node_balance(
            nodes=nodes,
            members=members,
            loads=loads,
            element_end_forces=element_end_forces,
            reactions=reactions,
            tolerance=tolerance,
        )
    overall_balance, overall_errors = _check_overall_balance(
        nodes=nodes,
        loads=loads,
        reactions=reactions,
        tolerance=tolerance,
    )
    stiffness_checks, stiffness_errors = _check_stiffness(result_data, tolerance)
    rebuilt_checks, rebuilt_errors = _check_rebuilt_stiffness(parsed_problem, tolerance)
    stiffness_checks.update(rebuilt_checks)
    energy_checks, energy_errors = _check_energy_balance(parsed_problem, node_displacements)
    stiffness_checks.update(energy_checks)

    coverage_errors = [
        f"结构化结果缺少以下支座节点反力: {missing_support_reactions}"
    ] if missing_support_reactions else []
    errors = coverage_errors + stiffness_errors + rebuilt_errors + energy_errors + node_errors + overall_errors
    passed = not errors
    max_node_error = max(
        (
            max(abs(item["fx_sum"]), abs(item["fy_sum"]), abs(item.get("mz_sum", 0.0)))
            for item in node_balance
        ),
        default=0.0,
    )
    max_overall_error = max(
        abs(overall_balance["fx"]),
        abs(overall_balance["fy"]),
        abs(overall_balance["moment"]),
    )

    if passed:
        feedback = (
            "力学验证通过：执行输出格式正确，未发现NaN/Inf，"
            "刚度矩阵检查、应变能校核、所有节点平衡和整体平衡均满足容差要求"
        )
    else:
        feedback = "力学验证失败：" + "；".join(errors[:5])

    return {
        "passed": passed,
        "error_type": None if passed else _classify_validation_errors(
            coverage_errors=coverage_errors,
            stiffness_errors=stiffness_errors,
            node_errors=node_errors,
            overall_errors=overall_errors,
            energy_errors=energy_errors,
        ),
        "feedback": feedback,
        "tolerance": tolerance,
        "node_balance": node_balance,
        "overall_balance": overall_balance,
        "stiffness_checks": stiffness_checks,
        "max_node_error": max_node_error,
        "max_overall_error": max_overall_error,
        "errors": errors,
        "units": result_data.get("units", {}),
        "checks": {
            "execution_success": True,
            "stdout_present": True,
            "finite_numbers": True,
            "structured_result": True,
            "result_field_complete": not coverage_errors,
            "member_force_coverage": True,
            "support_reaction_coverage": not coverage_errors,
            "node_displacement_coverage": bool(node_displacements),
            "element_end_force_coverage": bool(element_end_forces) if structure_type == "plane_frame" else True,
            "stiffness_symmetry": not any("对称" in error or "stiffness_checks" in error for error in stiffness_errors + rebuilt_errors),
            "reduced_stiffness_solvable": not any("秩" in error or "奇异" in error or "stiffness_checks" in error for error in stiffness_errors + rebuilt_errors),
            "strain_energy_balance": not energy_errors,
            "node_equilibrium": not node_errors,
            "overall_equilibrium": not overall_errors,
        },
    }


def _validate_mixed_results(parsed_problem: Dict[str, Any], result_data: Dict[str, Any]) -> Dict[str, Any]:
    """Deterministically validate a six-DOF space-beam/plate4 result."""

    errors: List[str] = []
    tolerance = float(result_data.get("tolerance", DEFAULT_TOLERANCE))
    node_ids = {int(node["id"]) for node in parsed_problem.get("nodes", [])}
    rows = result_data.get("node_displacements")
    if not isinstance(rows, list):
        return {
            "passed": False,
            "error_type": "missing_structured_result",
            "feedback": "混合结构结果缺少 node_displacements",
            "errors": ["缺少 node_displacements"],
            "checks": {"structured_result": False},
        }
    displacement_map: Dict[int, Dict[str, float]] = {}
    try:
        for row in rows:
            node_id = int(row["node_id"])
            displacement_map[node_id] = {label: float(row[label]) for label in MIXED_DOF_LABELS}
    except (KeyError, TypeError, ValueError) as exc:
        errors.append(f"六自由度节点位移格式错误: {exc}")
    if set(displacement_map) != node_ids:
        errors.append("六自由度节点位移未覆盖全部模型节点")

    expected_beams = {int(item["id"]) for item in parsed_problem.get("elements", []) if item.get("type") == "space_beam"}
    expected_plates = {int(item["id"]) for item in parsed_problem.get("elements", []) if item.get("type") == "plate4"}
    beam_results = result_data.get("element_end_forces", [])
    plate_results = result_data.get("plate_resultants", [])
    beam_ids = {int(item["element_id"]) for item in beam_results if isinstance(item, dict) and "element_id" in item}
    plate_ids = {int(item["element_id"]) for item in plate_results if isinstance(item, dict) and "element_id" in item}
    if beam_ids != expected_beams:
        errors.append("空间梁端力结果未覆盖全部 space_beam 单元")
    if plate_ids != expected_plates:
        errors.append("板壳结果未覆盖全部 plate4 单元")

    support_nodes = {int(item["node_id"]) for item in parsed_problem.get("supports", [])}
    reaction_nodes = {
        int(item["node_id"])
        for item in result_data.get("support_reactions", [])
        if isinstance(item, dict) and "node_id" in item
    }
    if reaction_nodes != support_nodes:
        errors.append("六分量支座反力未覆盖全部支座节点")

    checks = result_data.get("stiffness_checks") or {}
    relative_symmetry = float(checks.get("relative_symmetry_error", math.inf))
    rank = int(checks.get("reduced_rank", -1))
    size = int(checks.get("reduced_size", -2))
    equation_residual = float(checks.get("equation_residual_inf", math.inf))
    if relative_symmetry > 1.0e-8:
        errors.append(f"总体刚度矩阵相对对称误差过大: {relative_symmetry:.3e}")
    if rank != size or size <= 0:
        errors.append(f"约束后刚度矩阵秩不足: {rank}/{size}")
    load_scale = max(
        sum(abs(float(load.get(label, 0.0))) for load in parsed_problem.get("loads", []) for label in ["fx", "fy", "fz", "mx", "my", "mz"]),
        1.0,
    )
    if equation_residual > max(tolerance * load_scale, 1.0e-7):
        errors.append(f"约束方程残差过大: {equation_residual:.3e}")

    equilibrium = result_data.get("equilibrium_checks") or {}
    force_norm = float(equilibrium.get("force_residual_norm", math.inf))
    moment_norm = float(equilibrium.get("moment_residual_norm", math.inf))
    if force_norm > max(tolerance * load_scale, 1.0e-6):
        errors.append(f"三向整体力平衡误差过大: {force_norm:.3e}")
    if moment_norm > max(tolerance * load_scale * 10.0, 1.0e-5):
        errors.append(f"三向整体力矩平衡误差过大: {moment_norm:.3e}")

    energy = result_data.get("energy_checks") or {}
    energy_error = float(energy.get("relative_error", math.inf))
    if energy_error > 1.0e-8:
        errors.append(f"应变能与外力功相对误差过大: {energy_error:.3e}")

    independent_max_error = math.inf
    if not errors or displacement_map:
        try:
            rebuilt = solve_structural_model(parsed_problem)
            rebuilt_map = {int(row["node_id"]): row for row in rebuilt["node_displacements"]}
            independent_max_error = max(
                abs(displacement_map[node_id][label] - float(rebuilt_map[node_id][label]))
                for node_id in node_ids
                for label in MIXED_DOF_LABELS
            )
            reference_scale = max(
                max(abs(float(rebuilt_map[node_id][label])) for node_id in node_ids for label in MIXED_DOF_LABELS),
                1.0e-12,
            )
            if independent_max_error > max(1.0e-10, tolerance * reference_scale):
                errors.append(f"框架重建结果与执行结果不一致: {independent_max_error:.3e}")
        except Exception as exc:
            errors.append(f"框架侧混合刚度重建失败: {exc}")

    passed = not errors
    return {
        "passed": passed,
        "error_type": None if passed else "mixed_model_validation_error",
        "feedback": "空间梁-平板壳六自由度验证通过" if passed else "空间梁-平板壳验证失败：" + "；".join(errors[:5]),
        "errors": errors,
        "tolerance": tolerance,
        "stiffness_checks": checks,
        "equilibrium_checks": equilibrium,
        "energy_checks": energy,
        "max_rebuild_displacement_error": independent_max_error,
        "checks": {
            "execution_success": True,
            "structured_result": True,
            "node_displacement_coverage": set(displacement_map) == node_ids,
            "beam_force_coverage": beam_ids == expected_beams,
            "plate_resultant_coverage": plate_ids == expected_plates,
            "support_reaction_coverage": reaction_nodes == support_nodes,
            "stiffness_symmetry": relative_symmetry <= 1.0e-8,
            "reduced_stiffness_solvable": rank == size and size > 0,
            "six_component_equilibrium": force_norm <= max(tolerance * load_scale, 1.0e-6) and moment_norm <= max(tolerance * load_scale * 10.0, 1.0e-5),
            "energy_consistency": energy_error <= 1.0e-8,
            "framework_rebuild": independent_max_error <= max(1.0e-10, tolerance),
        },
    }


def extract_structured_result(stdout: str) -> Dict[str, Any]:
    """从 stdout 中提取结构化结果 JSON 对象。"""
    marker = RESULT_MARKER
    marker_index = stdout.find(marker)
    if marker_index < 0:
        marker = LEGACY_RESULT_MARKER
        marker_index = stdout.find(marker)
    if marker_index < 0:
        raise ValueError(
            "未找到结构化结果输出。生成代码必须打印 "
            "STRUCTURE_RESULT_JSON:{...}，用于确定性力学验证"
        )

    payload = stdout[marker_index + len(marker) :].strip()
    try:
        result, _ = json.JSONDecoder().raw_decode(payload)
    except JSONDecodeError as exc:
        raise ValueError(f"{marker} 后的内容不是合法JSON: {exc}") from exc

    if not isinstance(result, dict):
        raise ValueError("结构化结果必须是JSON对象")

    return result


def _node_map(parsed_problem: Dict[str, Any]) -> Dict[int, Dict[str, float]]:
    nodes: Dict[int, Dict[str, float]] = {}
    for node in parsed_problem.get("nodes", []):
        try:
            node_id = int(node["id"])
            nodes[node_id] = {
                "x": float(node["x"]),
                "y": float(node["y"]),
            }
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"节点数据不完整或格式错误: {node}") from exc

    if not nodes:
        raise ValueError("解析结果中没有节点数据，无法进行力学验证")

    return nodes


def _structure_type(parsed_problem: Dict[str, Any]) -> str:
    return parsed_problem.get("structure_type") or parsed_problem.get("analysis_model", {}).get("structure_type", "plane_truss")


def _member_map(
    parsed_problem: Dict[str, Any],
    nodes: Dict[int, Dict[str, float]],
) -> Dict[int, Dict[str, Any]]:
    members: Dict[int, Dict[str, Any]] = {}
    for member in parsed_problem.get("members", []):
        try:
            member_id = int(member["id"])
            node1 = int(member["node1"])
            node2 = int(member["node2"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"杆件数据不完整或格式错误: {member}") from exc

        if node1 not in nodes or node2 not in nodes:
            raise ValueError(f"杆件 {member_id} 引用了不存在的节点")

        x1, y1 = nodes[node1]["x"], nodes[node1]["y"]
        x2, y2 = nodes[node2]["x"], nodes[node2]["y"]
        dx = x2 - x1
        dy = y2 - y1
        length = math.hypot(dx, dy)
        if length <= 0:
            raise ValueError(f"杆件 {member_id} 两端节点重合，无法计算方向余弦")

        members[member_id] = {
            "node1": node1,
            "node2": node2,
            "length": length,
            "c": dx / length,
            "s": dy / length,
        }

    if not members:
        raise ValueError("解析结果中没有杆件数据，无法进行力学验证")

    return members


def _loads_by_node(
    parsed_problem: Dict[str, Any],
    nodes: Dict[int, Dict[str, float]],
) -> Dict[int, Dict[str, float]]:
    loads = {node_id: {"fx": 0.0, "fy": 0.0, "mz": 0.0} for node_id in nodes}
    for load in parsed_problem.get("loads", []):
        try:
            node_id = int(load["node_id"])
            fx = float(load.get("fx", 0.0))
            fy = float(load.get("fy", 0.0))
            mz = float(load.get("mz", load.get("moment", 0.0)))
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"荷载数据不完整或格式错误: {load}") from exc

        if node_id not in loads:
            raise ValueError(f"荷载引用了不存在的节点 {node_id}")

        loads[node_id]["fx"] += fx
        loads[node_id]["fy"] += fy
        loads[node_id]["mz"] += mz

    return loads


def _node_displacement_map(
    result_data: Dict[str, Any],
    nodes: Dict[int, Dict[str, float]],
    structure_type: str,
) -> Dict[int, Dict[str, float]]:
    raw = result_data.get("node_displacements")
    if raw is None:
        raise ValueError("结构化结果缺少 node_displacements 字段")

    dof_labels = ["ux", "uy", "theta"] if structure_type == "plane_frame" else ["ux", "uy"]
    displacements: Dict[int, Dict[str, float]] = {}
    if isinstance(raw, dict):
        for key, value in raw.items():
            node_id = _extract_int_id(key)
            if isinstance(value, dict):
                displacements[node_id] = {
                    label: float(value.get(label, 0.0))
                    for label in dof_labels
                }
            elif isinstance(value, list):
                if len(value) < len(dof_labels):
                    raise ValueError(f"节点 {node_id} 位移自由度数量不足")
                displacements[node_id] = {
                    label: float(value[index])
                    for index, label in enumerate(dof_labels)
                }
            else:
                raise ValueError(f"节点位移条目格式错误: {key}={value}")
    elif isinstance(raw, list):
        for item in raw:
            if not isinstance(item, dict):
                raise ValueError(f"node_displacements 中存在非对象条目: {item}")
            node_id = int(item["node_id"])
            displacements[node_id] = {
                label: float(item.get(label, 0.0))
                for label in dof_labels
            }
    else:
        raise ValueError("node_displacements 必须是数组或对象")

    missing = sorted(set(nodes) - set(displacements))
    if missing:
        raise ValueError(f"结构化结果缺少以下节点位移: {missing}")
    unknown = sorted(set(displacements) - set(nodes))
    if unknown:
        raise ValueError(f"结构化结果包含未知节点位移: {unknown}")
    return displacements


def _member_force_map(
    result_data: Dict[str, Any],
    members: Dict[int, Dict[str, Any]],
) -> Dict[int, float]:
    raw_forces = result_data.get("member_forces")
    if raw_forces is None:
        raise ValueError("结构化结果缺少 member_forces 字段")

    forces: Dict[int, float] = {}
    if isinstance(raw_forces, dict):
        iterator = raw_forces.items()
        for key, value in iterator:
            member_id = _extract_int_id(key)
            forces[member_id] = float(value)
    elif isinstance(raw_forces, list):
        for item in raw_forces:
            if not isinstance(item, dict):
                raise ValueError(f"member_forces 中存在非对象条目: {item}")
            try:
                member_id = int(item["member_id"])
                forces[member_id] = float(item["force"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"杆件内力条目格式错误: {item}") from exc
    else:
        raise ValueError("member_forces 必须是数组或对象")

    missing = sorted(set(members) - set(forces))
    if missing:
        raise ValueError(f"结构化结果缺少以下杆件内力: {missing}")

    unknown = sorted(set(forces) - set(members))
    if unknown:
        raise ValueError(f"结构化结果包含未知杆件内力: {unknown}")

    return forces


def _element_end_force_map(
    result_data: Dict[str, Any],
    members: Dict[int, Dict[str, Any]],
) -> Dict[int, Dict[str, float]]:
    raw_forces = result_data.get("element_end_forces")
    if raw_forces is None:
        raise ValueError("结构化结果缺少 element_end_forces 字段")

    forces: Dict[int, Dict[str, float]] = {}
    if isinstance(raw_forces, dict):
        items = raw_forces.items()
        for key, value in items:
            member_id = _extract_int_id(key)
            if not isinstance(value, dict):
                raise ValueError(f"杆端力条目格式错误: {key}={value}")
            forces[member_id] = _normalize_end_force_item(value)
    elif isinstance(raw_forces, list):
        for item in raw_forces:
            if not isinstance(item, dict):
                raise ValueError(f"element_end_forces 中存在非对象条目: {item}")
            try:
                member_id = int(item["member_id"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"杆端力条目缺少 member_id: {item}") from exc
            forces[member_id] = _normalize_end_force_item(item)
    else:
        raise ValueError("element_end_forces 必须是数组或对象")

    missing = sorted(set(members) - set(forces))
    if missing:
        raise ValueError(f"结构化结果缺少以下刚架单元杆端力: {missing}")
    unknown = sorted(set(forces) - set(members))
    if unknown:
        raise ValueError(f"结构化结果包含未知刚架单元杆端力: {unknown}")
    return forces


def _normalize_end_force_item(item: Dict[str, Any]) -> Dict[str, float]:
    keys = ["n_i", "v_i", "m_i", "n_j", "v_j", "m_j"]
    if all(key in item for key in keys):
        return {key: float(item[key]) for key in keys}
    if "forces" in item and isinstance(item["forces"], list) and len(item["forces"]) >= 6:
        return {key: float(item["forces"][index]) for index, key in enumerate(keys)}
    raise ValueError(f"杆端力需要包含 n_i, v_i, m_i, n_j, v_j, m_j: {item}")


def _reaction_map(
    result_data: Dict[str, Any],
    nodes: Dict[int, Dict[str, float]],
) -> Dict[int, Dict[str, float]]:
    reactions = {node_id: {"rx": 0.0, "ry": 0.0, "mz": 0.0} for node_id in nodes}
    raw_reactions = result_data.get("support_reactions")
    if raw_reactions is None:
        raise ValueError("结构化结果缺少 support_reactions 字段")

    if isinstance(raw_reactions, dict):
        for key, value in raw_reactions.items():
            match = re.fullmatch(r"R?(\d+)([xyXYmM]|theta|mz)", str(key).strip())
            if not match:
                raise ValueError(f"支座反力键格式错误: {key}")
            node_id = int(match.group(1))
            axis_key = match.group(2).lower()
            axis = "rx" if axis_key == "x" else "ry" if axis_key == "y" else "mz"
            if node_id not in reactions:
                raise ValueError(f"支座反力引用了不存在的节点 {node_id}")
            reactions[node_id][axis] += float(value)
    elif isinstance(raw_reactions, list):
        for item in raw_reactions:
            if not isinstance(item, dict):
                raise ValueError(f"support_reactions 中存在非对象条目: {item}")
            try:
                node_id = int(item["node_id"])
                rx = float(item.get("rx", 0.0))
                ry = float(item.get("ry", 0.0))
                mz = float(item.get("mz", item.get("moment", 0.0)))
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"支座反力条目格式错误: {item}") from exc

            if node_id not in reactions:
                raise ValueError(f"支座反力引用了不存在的节点 {node_id}")

            reactions[node_id]["rx"] += rx
            reactions[node_id]["ry"] += ry
            reactions[node_id]["mz"] += mz
    else:
        raise ValueError("support_reactions 必须是数组或对象")

    return reactions


def _missing_support_reactions(
    parsed_problem: Dict[str, Any],
    result_data: Dict[str, Any],
    nodes: Dict[int, Dict[str, float]],
) -> List[int]:
    support_nodes = {
        node_id
        for support in parsed_problem.get("supports", [])
        for node_id in [_safe_int(support.get("node_id"))]
        if node_id is not None and node_id in nodes
    }
    provided_nodes = _provided_reaction_node_ids(result_data)
    return sorted(support_nodes - provided_nodes)


def _provided_reaction_node_ids(result_data: Dict[str, Any]) -> set:
    raw_reactions = result_data.get("support_reactions")
    provided = set()
    if isinstance(raw_reactions, dict):
        for key in raw_reactions:
            match = re.fullmatch(r"R?(\d+)([xyXYmM]|theta|mz)", str(key).strip())
            if match:
                provided.add(int(match.group(1)))
    elif isinstance(raw_reactions, list):
        for item in raw_reactions:
            if isinstance(item, dict) and "node_id" in item:
                try:
                    provided.add(int(item["node_id"]))
                except (TypeError, ValueError):
                    pass
    return provided


def _safe_int(value: Any) -> Optional[int]:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _check_stiffness(result_data: Dict[str, Any], tolerance: float) -> Tuple[Dict[str, Any], List[str]]:
    raw = result_data.get("stiffness_checks")
    if not isinstance(raw, dict):
        return {}, ["结构化结果缺少 stiffness_checks 字段"]

    errors: List[str] = []
    checks: Dict[str, Any] = {}

    symmetry_error = _optional_float(raw, "global_symmetry_error")
    if symmetry_error is None:
        errors.append("stiffness_checks 缺少 global_symmetry_error")
    else:
        checks["global_symmetry_error"] = symmetry_error
        if not math.isfinite(symmetry_error) or symmetry_error > max(tolerance, 1e-8):
            errors.append(f"总体刚度矩阵对称性误差过大: {symmetry_error:.6g}")

    reduced_rank = _optional_float(raw, "reduced_rank")
    reduced_size = _optional_float(raw, "reduced_size")
    if reduced_rank is None or reduced_size is None:
        errors.append("stiffness_checks 缺少 reduced_rank 或 reduced_size")
    else:
        checks["reduced_rank"] = int(round(reduced_rank))
        checks["reduced_size"] = int(round(reduced_size))
        if reduced_size <= 0 or reduced_rank < reduced_size:
            errors.append(
                f"约束后刚度矩阵秩不足，可能奇异: rank={reduced_rank:g}, size={reduced_size:g}"
            )

    condition_number = _optional_float(raw, "condition_number")
    if condition_number is None:
        errors.append("stiffness_checks 缺少 condition_number")
    else:
        checks["condition_number"] = condition_number
        if not math.isfinite(condition_number) or condition_number <= 0:
            errors.append(f"约束后刚度矩阵条件数无效: {condition_number}")
        elif condition_number > 1e15:
            errors.append(f"约束后刚度矩阵条件数过大: {condition_number:.6g}")

    return checks, errors


def _check_rebuilt_stiffness(parsed_problem: Dict[str, Any], tolerance: float) -> Tuple[Dict[str, Any], List[str]]:
    try:
        rebuilt = rebuild_stiffness(parsed_problem)
    except Exception as exc:
        return {}, [f"框架侧刚度矩阵重建失败: {exc}"]

    checks = {
        "rebuilt_global_symmetry_error": rebuilt["global_symmetry_error"],
        "rebuilt_reduced_rank": rebuilt["reduced_rank"],
        "rebuilt_reduced_size": rebuilt["reduced_size"],
        "rebuilt_condition_number": rebuilt["condition_number"],
    }
    errors: List[str] = []
    if not math.isfinite(rebuilt["global_symmetry_error"]) or rebuilt["global_symmetry_error"] > max(tolerance, 1e-8):
        errors.append(f"框架侧总体刚度矩阵对称性误差过大: {rebuilt['global_symmetry_error']:.6g}")
    if rebuilt["reduced_size"] <= 0 or rebuilt["reduced_rank"] < rebuilt["reduced_size"]:
        errors.append(
            f"框架侧约束后刚度矩阵秩不足，可能奇异: rank={rebuilt['reduced_rank']}, size={rebuilt['reduced_size']}"
        )
    if not math.isfinite(rebuilt["condition_number"]) or rebuilt["condition_number"] <= 0:
        errors.append("框架侧约束后刚度矩阵条件数无效")
    elif rebuilt["condition_number"] > 1e15:
        errors.append(f"框架侧约束后刚度矩阵条件数过大: {rebuilt['condition_number']:.6g}")
    return checks, errors


def _check_energy_balance(
    parsed_problem: Dict[str, Any],
    node_displacements: Dict[int, Dict[str, float]],
) -> Tuple[Dict[str, Any], List[str]]:
    try:
        rebuilt = rebuild_stiffness(parsed_problem)
        K = rebuilt["K"]
        dof_per_node = int(rebuilt["dof_per_node"])
        d = np.zeros(K.shape[0], dtype=float)

        for node_id, node_index in rebuilt["node_index"].items():
            values = node_displacements.get(node_id)
            if values is None:
                raise ValueError(f"缺少节点 {node_id} 位移，无法进行应变能校核")
            base = node_index * dof_per_node
            for local_index, label in enumerate(rebuilt["dof_labels"]):
                d[base + local_index] = float(values.get(label, 0.0))

        F = load_vector(parsed_problem, dof_per_node, rebuilt["node_index"])
        strain_energy = float(0.5 * d @ K @ d)
        external_work = float(0.5 * d @ F)
        denominator = max(abs(external_work), ENERGY_EPSILON)
        relative_error = abs(external_work - strain_energy) / denominator
    except Exception as exc:
        return {}, [f"应变能校核失败: {exc}"]

    checks = {
        "strain_energy": strain_energy,
        "external_work": external_work,
        "energy_relative_error": relative_error,
        "energy_relative_tolerance": ENERGY_RELATIVE_TOLERANCE,
        "energy_epsilon": ENERGY_EPSILON,
    }

    errors: List[str] = []
    if not all(math.isfinite(value) for value in [strain_energy, external_work, relative_error]):
        errors.append("应变能校核包含非有限数值")
    elif relative_error > ENERGY_RELATIVE_TOLERANCE:
        errors.append(
            "应变能与外力功不一致: "
            f"η={relative_error:.6g}, U_strain={strain_energy:.6g}, "
            f"W_ext={external_work:.6g}, 阈值={ENERGY_RELATIVE_TOLERANCE:g}"
        )

    return checks, errors


def _optional_float(raw: Dict[str, Any], key: str) -> Optional[float]:
    if key not in raw:
        return None
    try:
        return float(raw[key])
    except (TypeError, ValueError):
        return None


def _result_tolerance(result_data: Dict[str, Any]) -> float:
    try:
        tolerance = float(result_data.get("tolerance", DEFAULT_TOLERANCE))
    except (TypeError, ValueError) as exc:
        raise ValueError("tolerance 必须是数值") from exc

    if tolerance <= 0:
        raise ValueError("tolerance 必须大于0")

    return tolerance


def _check_node_balance(
    nodes: Dict[int, Dict[str, float]],
    members: Dict[int, Dict[str, Any]],
    loads: Dict[int, Dict[str, float]],
    member_forces: Dict[int, float],
    reactions: Dict[int, Dict[str, float]],
    tolerance: float,
) -> Tuple[List[Dict[str, Any]], List[str]]:
    sums = {
        node_id: {
            "fx": loads[node_id]["fx"] + reactions[node_id]["rx"],
            "fy": loads[node_id]["fy"] + reactions[node_id]["ry"],
        }
        for node_id in nodes
    }

    for member_id, member in members.items():
        force = member_forces[member_id]
        c = member["c"]
        s = member["s"]
        node1 = member["node1"]
        node2 = member["node2"]

        # 正值为拉力：杆件对 node1 的力指向 node2，对 node2 的力指向 node1。
        sums[node1]["fx"] += force * c
        sums[node1]["fy"] += force * s
        sums[node2]["fx"] -= force * c
        sums[node2]["fy"] -= force * s

    node_balance = []
    errors = []
    for node_id in sorted(sums):
        fx_sum = sums[node_id]["fx"]
        fy_sum = sums[node_id]["fy"]
        balanced = abs(fx_sum) <= tolerance and abs(fy_sum) <= tolerance
        node_balance.append(
            {
                "node_id": node_id,
                "fx_sum": fx_sum,
                "fy_sum": fy_sum,
                "balanced": balanced,
            }
        )
        if not balanced:
            errors.append(
                f"节点 {node_id} 不平衡: ΣFx={fx_sum:.6g}, ΣFy={fy_sum:.6g}, 容差={tolerance:g}"
            )

    return node_balance, errors


def _check_frame_node_balance(
    nodes: Dict[int, Dict[str, float]],
    members: Dict[int, Dict[str, Any]],
    loads: Dict[int, Dict[str, float]],
    element_end_forces: Dict[int, Dict[str, float]],
    reactions: Dict[int, Dict[str, float]],
    tolerance: float,
) -> Tuple[List[Dict[str, Any]], List[str]]:
    sums = {
        node_id: {
            "fx": loads[node_id]["fx"] + reactions[node_id]["rx"],
            "fy": loads[node_id]["fy"] + reactions[node_id]["ry"],
            "mz": loads[node_id].get("mz", 0.0) + reactions[node_id].get("mz", 0.0),
        }
        for node_id in nodes
    }

    for member_id, member in members.items():
        end_forces = element_end_forces[member_id]
        c = member["c"]
        s = member["s"]
        node_i = member["node1"]
        node_j = member["node2"]

        _add_frame_end_force_to_node(
            sums[node_i],
            c=c,
            s=s,
            n_local=end_forces["n_i"],
            v_local=end_forces["v_i"],
            m_local=end_forces["m_i"],
        )
        _add_frame_end_force_to_node(
            sums[node_j],
            c=c,
            s=s,
            n_local=end_forces["n_j"],
            v_local=end_forces["v_j"],
            m_local=end_forces["m_j"],
        )

    node_balance = []
    errors = []
    for node_id in sorted(sums):
        fx_sum = sums[node_id]["fx"]
        fy_sum = sums[node_id]["fy"]
        mz_sum = sums[node_id]["mz"]
        balanced = (
            abs(fx_sum) <= tolerance
            and abs(fy_sum) <= tolerance
            and abs(mz_sum) <= tolerance
        )
        node_balance.append(
            {
                "node_id": node_id,
                "fx_sum": fx_sum,
                "fy_sum": fy_sum,
                "mz_sum": mz_sum,
                "balanced": balanced,
            }
        )
        if not balanced:
            errors.append(
                f"刚架节点 {node_id} 不平衡: ΣFx={fx_sum:.6g}, "
                f"ΣFy={fy_sum:.6g}, ΣM={mz_sum:.6g}, 容差={tolerance:g}"
            )

    return node_balance, errors


def _add_frame_end_force_to_node(
    node_sum: Dict[str, float],
    c: float,
    s: float,
    n_local: float,
    v_local: float,
    m_local: float,
) -> None:
    # element_end_forces is q_e = k_e u_e, the force applied by the node to the
    # element. Node equilibrium needs the opposite force applied by the element.
    node_sum["fx"] -= c * n_local - s * v_local
    node_sum["fy"] -= s * n_local + c * v_local
    node_sum["mz"] -= m_local


def _check_overall_balance(
    nodes: Dict[int, Dict[str, float]],
    loads: Dict[int, Dict[str, float]],
    reactions: Dict[int, Dict[str, float]],
    tolerance: float,
) -> Tuple[Dict[str, float], List[str]]:
    fx_sum = 0.0
    fy_sum = 0.0
    moment_sum = 0.0

    for node_id, node in nodes.items():
        fx = loads[node_id]["fx"] + reactions[node_id]["rx"]
        fy = loads[node_id]["fy"] + reactions[node_id]["ry"]
        mz = loads[node_id].get("mz", 0.0) + reactions[node_id].get("mz", 0.0)
        fx_sum += fx
        fy_sum += fy
        moment_sum += node["x"] * fy - node["y"] * fx + mz

    errors = []
    if abs(fx_sum) > tolerance:
        errors.append(f"整体水平方向不平衡: ΣFx={fx_sum:.6g}, 容差={tolerance:g}")
    if abs(fy_sum) > tolerance:
        errors.append(f"整体竖向不平衡: ΣFy={fy_sum:.6g}, 容差={tolerance:g}")
    if abs(moment_sum) > tolerance:
        errors.append(f"整体力矩不平衡: ΣM={moment_sum:.6g}, 容差={tolerance:g}")

    return {"fx": fx_sum, "fy": fy_sum, "moment": moment_sum}, errors


def _extract_int_id(value: Any) -> int:
    match = re.search(r"\d+", str(value))
    if not match:
        raise ValueError(f"无法从 {value!r} 中提取编号")
    return int(match.group())


def _classify_validation_message(message: str) -> str:
    if "TRUSS_RESULT_JSON" in message or "STRUCTURE_RESULT_JSON" in message or "结构化结果" in message:
        return "missing_json_output"
    if "NaN" in message or "Inf" in message:
        return "non_finite_result"
    if "杆件内力" in message or "支座反力" in message or "节点位移" in message or "杆端力" in message:
        return "missing_result_field"
    return "validation_error"


def _classify_validation_errors(
    coverage_errors: List[str],
    stiffness_errors: List[str],
    node_errors: List[str],
    overall_errors: List[str],
    energy_errors: List[str],
) -> str:
    if coverage_errors:
        return "missing_result_field"
    if any("秩" in error or "奇异" in error for error in stiffness_errors):
        return "singular_matrix"
    if stiffness_errors:
        return "stiffness_check_failed"
    if energy_errors:
        return "energy_check_failed"
    if node_errors:
        return "node_unbalanced"
    if overall_errors:
        return "overall_unbalanced"
    return "validation_error"


def extract_forces_from_output(stdout: str) -> Dict[int, float]:
    """兼容旧报告输出格式的杆件内力提取函数。确定性验证不再依赖此函数。"""
    forces = {}
    patterns = [
        r"F(\d+)\s*[=:]\s*(-?\d+\.?\d*)",
        r"Member\s+(\d+).*?(-?\d+\.?\d*)\s*N",
        r"杆件\s*(\d+).*?(-?\d+\.?\d*)",
    ]

    for pattern in patterns:
        matches = re.findall(pattern, stdout)
        for match in matches:
            forces[int(match[0])] = float(match[1])

    return forces


def extract_reactions_from_output(stdout: str) -> Dict[str, float]:
    """兼容旧报告输出格式的支座反力提取函数。确定性验证不再依赖此函数。"""
    reactions = {}
    patterns = [
        r"R(\d+)([xy])\s*[=:]\s*(-?\d+\.?\d*)",
        r"Reaction.*?(\d+).*?([xy]).*?(-?\d+\.?\d*)",
    ]

    for pattern in patterns:
        matches = re.findall(pattern, stdout, re.IGNORECASE)
        for match in matches:
            node_id = match[0]
            direction = match[1].lower()
            reactions[f"R{node_id}{direction}"] = float(match[2])

    return reactions
