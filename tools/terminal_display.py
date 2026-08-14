"""
User-facing terminal presentation helpers.

The workflow still keeps structured JSON internally for validation and report
generation. This module only controls what is printed to the console.
"""
import json
import os
import re
from typing import Any, Dict, Iterable, List, Optional


RESULT_MARKERS = ("STRUCTURE_RESULT_JSON:", "TRUSS_RESULT_JSON:")


def debug_output_enabled() -> bool:
    value = (
        os.getenv("STRUCTURAL_AGENT_DEBUG")
        or os.getenv("AGENT_DEBUG_OUTPUT")
        or os.getenv("DEBUG_OUTPUT")
        or ""
    ).strip().lower()
    return value in {"1", "true", "yes", "on", "debug"}


def print_section(title: str) -> None:
    print(f"\n{'=' * 60}")
    print(title)
    print(f"{'=' * 60}")


def print_section_end() -> None:
    print(f"{'=' * 60}\n")


def display_parsed_problem(problem: Dict[str, Any], validation: Optional[Dict[str, Any]] = None) -> None:
    print_section("📌 结构信息")
    print(f"已识别：{_structure_type_label(problem)}")
    print(
        "规模："
        f"{len(problem.get('nodes', []))} 个节点，"
        f"{len(problem.get('members', []))} 根构件，"
        f"{len(problem.get('loads', []))} 个荷载，"
        f"{len(problem.get('supports', []))} 个支座"
    )

    material_text = _material_summary(problem.get("materials", {}))
    section_text = _section_summary(problem.get("sections", {}))
    if material_text:
        print(f"材料：{material_text}")
    if section_text:
        print(f"截面：{section_text}")

    validation = validation or {}
    if validation.get("passed") is True:
        print("输入检查：信息完整，可以进入有限元求解。")
    elif validation.get("errors"):
        print("输入检查：仍有信息需要确认。")
        for error in validation.get("errors", [])[:5]:
            print(f"- {error}")
    print_section_end()


def display_plan(plan: Dict[str, Any]) -> None:
    print_section("📋 求解方案")
    print(f"方法：{_method_label(plan.get('method'))}")
    if plan.get("node_count") is not None and plan.get("member_count") is not None:
        print(f"模型规模：{plan.get('node_count')} 个节点，{plan.get('member_count')} 根构件")
    if plan.get("dof_per_node") is not None and plan.get("total_dof") is not None:
        labels = "、".join(_dof_label(item) for item in plan.get("dof_labels", []))
        print(f"自由度：每节点 {plan.get('dof_per_node')} 个（{labels}），总计 {plan.get('total_dof')} 个")

    steps = [_step_label(step) for step in plan.get("required_steps", [])]
    if steps:
        print("计算流程：" + " → ".join(steps[:8]))
    outputs = [_output_label(item) for item in plan.get("expected_outputs", [])]
    if outputs:
        print("输出结果：" + "、".join(outputs))
    _print_warnings(plan.get("warnings"))
    print_section_end()


def display_derivation(derivation: Dict[str, Any], validation: Optional[Dict[str, Any]] = None) -> None:
    print_section("🔬 理论推导")
    print(f"方法：{_method_label(derivation.get('method'))}")
    print(f"适用模型：{_derivation_model_label(derivation)}")
    print("推导内容：已完成单元刚度、坐标转换、总体组装、边界处理、位移求解、内力和支座反力恢复。")

    validation = validation or {}
    _print_warnings(validation.get("warnings"))
    _print_warnings(derivation.get("warnings"))
    print_section_end()


def display_code_generation(validation: Dict[str, Any]) -> None:
    print_section("💻 计算程序")
    if validation.get("passed", False):
        print("计算代码已生成，并通过静态检查。")
    else:
        print("计算代码已生成，但静态检查发现问题：")
        for error in validation.get("errors", [])[:8]:
            print(f"- {error}")
    print_section_end()


def display_execution_result(result: Dict[str, Any]) -> None:
    print_section("⚙️ 执行计算")
    if result.get("success", False):
        print("执行状态：成功")
    else:
        print(f"执行状态：失败（{result.get('error', '未知错误')}）")

    structured_result = result.get("structured_result")
    if isinstance(structured_result, dict):
        _print_structured_result_summary(structured_result)
    elif result.get("structured_result_error"):
        print(f"结果读取：{result['structured_result_error']}")

    user_stdout = user_facing_stdout(result.get("stdout", ""))
    if user_stdout:
        print("\n程序输出：")
        print(user_stdout)

    if result.get("stderr") and debug_output_enabled():
        print("\n警告/错误：")
        print(_shorten(_sanitize_terminal_text(result["stderr"]), 1200))
    elif result.get("stderr"):
        print("\n程序产生了警告或错误信息；如需查看原始细节，请设置 STRUCTURAL_AGENT_DEBUG=true。")
    print_section_end()


def display_verification(verification: Dict[str, Any]) -> None:
    print_section("✅ 验证结果")
    if verification.get("passed", False):
        print("验证状态：通过")
    else:
        print("验证状态：未通过")

    feedback = verification.get("feedback")
    if feedback:
        print(f"说明：{feedback}")
    checks = verification.get("checks") or {}
    passed_items = [_check_label(key) for key, value in checks.items() if value is True]
    failed_items = [_check_label(key) for key, value in checks.items() if value is False]
    if passed_items:
        print("已通过：" + "、".join(passed_items[:8]))
    if failed_items:
        print("需检查：" + "、".join(failed_items[:8]))

    errors = verification.get("errors") or []
    for error in errors[:5]:
        print(f"- {error}")
    print_section_end()


def user_facing_stdout(stdout: str) -> str:
    """Remove machine-readable result JSON from executed-code stdout."""
    if not stdout:
        return ""

    text = stdout
    for marker in RESULT_MARKERS:
        text = _strip_marker_payload(text, marker)

    cleaned_lines: List[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped == "Libraries preloaded successfully":
            continue
        if _looks_like_json_blob(stripped):
            continue
        if _looks_like_formula_or_internal_text(stripped):
            continue
        cleaned = _sanitize_terminal_text(stripped)
        if cleaned:
            cleaned_lines.append(cleaned)
    return "\n".join(cleaned_lines).strip()


def _strip_marker_payload(text: str, marker: str) -> str:
    marker_index = text.find(marker)
    while marker_index >= 0:
        before = text[:marker_index].rstrip()
        payload = text[marker_index + len(marker) :].lstrip()
        after = ""
        try:
            _result, end_index = json.JSONDecoder().raw_decode(payload)
            after = payload[end_index:].lstrip()
        except json.JSONDecodeError:
            after = ""
        text = (before + "\n" + after).strip()
        marker_index = text.find(marker)
    return text


def _print_structured_result_summary(result: Dict[str, Any]) -> None:
    displacements = result.get("node_displacements") or []
    member_forces = result.get("member_forces") or []
    end_forces = result.get("element_end_forces") or []
    plate_resultants = result.get("plate_resultants") or []
    reactions = result.get("support_reactions") or []
    plate_summary = (
        f"，{_collection_count(plate_resultants)} 组板壳内力"
        if plate_resultants
        else ""
    )
    print(
        "结果摘要："
        f"{_collection_count(displacements)} 个节点位移，"
        f"{_collection_count(member_forces) or _collection_count(end_forces)} 组构件内力"
        f"{plate_summary}，"
        f"{_collection_count(reactions)} 组支座反力"
    )

    for line in _sample_displacements(displacements):
        print(line)
    for line in _sample_forces(member_forces or end_forces):
        print(line)
    for line in _sample_reactions(reactions):
        print(line)


def _sample_displacements(displacements: Any) -> List[str]:
    items = _iter_result_items(displacements)[:3]
    lines = []
    for key, value in items:
        if isinstance(value, dict):
            node_id = value.get("node_id", key)
            parts = []
            for label in ("ux", "uy", "uz", "rx", "ry", "rz", "theta"):
                if label in value:
                    parts.append(f"{_dof_label(label)}={_format_number(value[label])}")
            if parts:
                lines.append(f"位移：节点 {node_id}，" + "，".join(parts))
        elif isinstance(value, list) and len(value) >= 2:
            lines.append(f"位移：节点 {key}，水平位移={_format_number(value[0])}，竖向位移={_format_number(value[1])}")
    return lines


def _sample_forces(forces: Any) -> List[str]:
    items = _iter_result_items(forces)[:3]
    lines = []
    for key, value in items:
        if isinstance(value, dict):
            member_id = value.get("member_id", key)
            if "force" in value:
                lines.append(f"内力：构件 {member_id}，N={_format_number(value['force'])}")
            elif {"n_i", "v_i", "m_i", "n_j", "v_j", "m_j"}.issubset(value):
                lines.append(
                    f"杆端力：构件 {member_id}，"
                    f"端部i轴力={_format_number(value['n_i'])}，"
                    f"端部i剪力={_format_number(value['v_i'])}，"
                    f"端部i弯矩={_format_number(value['m_i'])}"
                )
            elif isinstance(value.get("local_i"), dict):
                local_i = value["local_i"]
                element_id = value.get("element_id", key)
                parts = []
                for label, display in (("n", "N"), ("vy", "Vy"), ("vz", "Vz"), ("t", "T"), ("my", "My"), ("mz", "Mz")):
                    if label in local_i:
                        parts.append(f"{display}={_format_number(local_i[label])}")
                if parts:
                    lines.append(f"杆端力：构件 {element_id}，端部i " + "，".join(parts))
        else:
            lines.append(f"内力：构件 {key}，N={_format_number(value)}")
    return lines


def _sample_reactions(reactions: Any) -> List[str]:
    items = _iter_result_items(reactions)[:3]
    lines = []
    for key, value in items:
        if isinstance(value, dict):
            node_id = value.get("node_id", key)
            parts = []
            labels = ("fx", "fy", "fz", "mx", "my", "mz") if "fx" in value else ("rx", "ry", "mz")
            for label in labels:
                if label in value:
                    parts.append(f"{_reaction_label(label)}={_format_number(value[label])}")
            if parts:
                lines.append(f"反力：节点 {node_id}，" + "，".join(parts))
        else:
            lines.append(f"反力：{key}={_format_number(value)}")
    return lines


def _iter_result_items(value: Any) -> List[Any]:
    if isinstance(value, dict):
        return list(value.items())
    if isinstance(value, list):
        return [(item.get("node_id", item.get("member_id", index + 1)) if isinstance(item, dict) else index + 1, item) for index, item in enumerate(value)]
    return []


def _collection_count(value: Any) -> int:
    if isinstance(value, (list, dict)):
        return len(value)
    return 0


def _structure_type_label(problem: Dict[str, Any]) -> str:
    return {
        "plane_truss": "平面桁架",
        "plane_frame": "平面刚架",
        "space_beam_plate": "空间梁—平板壳混合结构",
    }.get(problem.get("structure_type"), "杆系结构")


def _method_label(method: Any) -> str:
    return {
        "direct_stiffness_method": "有限元直接刚度法",
    }.get(str(method), str(method or "有限元直接刚度法"))


def _derivation_model_label(derivation: Dict[str, Any]) -> str:
    structure_type = derivation.get("structure_type")
    dof_per_node = derivation.get("dof_per_node")
    if structure_type == "plane_frame":
        return f"平面刚架，每节点 {dof_per_node or 3} 个自由度"
    if structure_type == "plane_truss":
        return f"平面桁架，每节点 {dof_per_node or 2} 个自由度"
    if structure_type == "space_beam_plate":
        return f"空间梁—平板壳混合结构，每节点 {dof_per_node or 6} 个自由度"
    if dof_per_node:
        return f"杆系结构，每节点 {dof_per_node} 个自由度"
    return "杆系结构"


def _dof_label(label: Any) -> str:
    return {
        "ux": "水平位移",
        "uy": "竖向位移",
        "uz": "竖向位移 Uz",
        "rx": "绕 x 转角",
        "ry": "绕 y 转角",
        "rz": "绕 z 转角",
        "theta": "转角",
    }.get(str(label), str(label))


def _reaction_label(label: Any) -> str:
    return {
        "rx": "水平反力",
        "ry": "竖向反力",
        "fx": "x 向反力",
        "fy": "y 向反力",
        "fz": "z 向反力",
        "mx": "x 向约束力矩",
        "my": "y 向约束力矩",
        "mz": "约束弯矩",
    }.get(str(label), str(label))


def _material_summary(materials: Dict[str, Any]) -> str:
    if not isinstance(materials, dict):
        return ""
    parts = []
    if "E" in materials:
        parts.append(f"E={_format_number(materials['E'])}")
    if "G" in materials:
        parts.append(f"G={_format_number(materials['G'])}")
    return "，".join(parts)


def _section_summary(sections: Dict[str, Any]) -> str:
    if not isinstance(sections, dict):
        return ""
    parts = []
    for key in ("A", "I", "Iz"):
        if key in sections:
            parts.append(f"{key}={_format_number(sections[key])}")
    return "，".join(parts)


def _step_label(step: Any) -> str:
    return {
        "build_global_dof_mapping": "建立自由度",
        "compute_element_length_and_direction_cosines": "计算几何参数",
        "compute_global_element_stiffness": "形成单元刚度",
        "compute_frame_element_stiffness": "形成刚架单元刚度",
        "assemble_global_stiffness": "组装总体刚度",
        "assemble_load_vector": "组装荷载",
        "apply_boundary_conditions": "施加边界条件",
        "solve_displacements": "求解位移",
        "recover_member_forces": "恢复杆件内力",
        "recover_frame_end_forces": "恢复杆端力",
        "recover_support_reactions": "计算支座反力",
        "emit_structured_result_json": "输出校验数据",
    }.get(str(step), str(step))


def _output_label(output: Any) -> str:
    return {
        "node_displacements": "节点位移",
        "member_forces": "杆件轴力",
        "element_end_forces": "杆端力",
        "support_reactions": "支座反力",
        "stiffness_checks": "刚度矩阵检查",
    }.get(str(output), str(output))


def _check_label(check: Any) -> str:
    return {
        "execution_success": "程序执行",
        "stdout_present": "输出存在",
        "finite_numbers": "数值有限",
        "structured_result": "结构化结果",
        "result_field_complete": "结果字段完整",
        "member_force_coverage": "构件内力覆盖",
        "support_reaction_coverage": "支座反力覆盖",
        "node_displacement_coverage": "节点位移覆盖",
        "element_end_force_coverage": "杆端力覆盖",
        "stiffness_symmetry": "刚度矩阵对称性",
        "reduced_stiffness_solvable": "约束后方程可解",
        "strain_energy_balance": "应变能校核",
        "node_equilibrium": "节点平衡",
        "overall_equilibrium": "整体平衡",
    }.get(str(check), str(check))


def _print_warnings(warnings: Optional[Iterable[Any]]) -> None:
    if not warnings:
        return
    if isinstance(warnings, str):
        warnings = [warnings]
    printed = set()
    for warning in list(warnings)[:5]:
        message = _user_facing_warning(str(warning))
        if not message or message in printed:
            continue
        printed.add(message)
        print(f"提示：{message}")


def _user_facing_warning(warning: str) -> str:
    if debug_output_enabled():
        return warning

    if "LLM规划JSON解析失败" in warning:
        return "求解规划输出格式不完整，已自动采用内置标准求解方案。"
    if "LLM推导JSON不可解析" in warning or "推导JSON解析失败" in warning:
        return "理论推导输出格式不完整，已自动采用内置直接刚度法公式。"
    if "理论推导服务连接失败" in warning:
        return "理论推导服务连接失败，已自动采用内置直接刚度法公式继续分析。"
    if "JSON" in warning and ("解析失败" in warning or "不可解析" in warning):
        return "中间结果格式不完整，已自动采用内置稳健方案继续处理。"
    return warning


def _format_number(value: Any) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if number == 0:
        return "0"
    abs_number = abs(number)
    if abs_number >= 1e5 or abs_number < 1e-3:
        return f"{number:.4e}"
    return f"{number:.6g}"


def _shorten(text: str, max_chars: int) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 3].rstrip() + "..."


def _looks_like_json_blob(text: str) -> bool:
    return (text.startswith("{") and text.endswith("}")) or (text.startswith("[") and text.endswith("]"))


def _looks_like_formula_or_internal_text(text: str) -> bool:
    formula_markers = [
        r"\begin{",
        r"\end{",
        r"\mathbf",
        r"\frac",
        r"\sum",
        r"\Rightarrow",
        "K_{",
        "k^e",
        "u_f",
        "F_f",
    ]
    if any(marker in text for marker in formula_markers):
        return True
    if text.count("\\") >= 3 and any(token in text for token in ["matrix", "begin", "mathbf"]):
        return True
    if text.startswith("[[") or (text.count("[") + text.count("]") >= 6):
        return True
    return False


def _sanitize_terminal_text(text: str) -> str:
    lines = []
    for line in str(text).splitlines():
        stripped = line.strip()
        if not stripped or _looks_like_formula_or_internal_text(stripped):
            continue
        lines.append(stripped)
    return "\n".join(lines) if lines else ""
