"""
Structured input validation for plane truss and plane frame analysis.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple


SUPPORTED_STRUCTURE_TYPES = {"plane_truss", "plane_frame", "space_beam_plate"}

SUPPORT_ALIASES = {
    "fixed": "fixed",
    "fix": "fixed",
    "固定": "fixed",
    "固定支座": "fixed",
    "固支": "fixed",
    "pinned": "pinned",
    "pin": "pinned",
    "hinged": "pinned",
    "铰": "pinned",
    "铰接": "pinned",
    "铰支座": "pinned",
    "roller": "roller",
    "roller_vertical": "roller",
    "vertical_roller": "roller",
    "roller_y": "roller",
    "roller-y": "roller",
    "rolling": "roller",
    "滚动": "roller",
    "滚动支座": "roller",
    "竖向滚支": "roller",
    "竖向滚动支座": "roller",
    "滑动": "roller",
}


def validate_parsed_problem(parsed_problem: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Validate and normalize parsed structural analysis input."""
    errors: List[str] = []
    warnings: List[str] = []

    if not isinstance(parsed_problem, dict):
        return {}, _result(False, ["解析结果不是JSON对象"], warnings)

    if _normalize_structure_type(parsed_problem.get("structure_type")) == "space_beam_plate":
        return _validate_mixed_problem(parsed_problem)

    normalized: Dict[str, Any] = dict(parsed_problem)
    structure_type = _normalize_structure_type(parsed_problem.get("structure_type"))
    if structure_type is None:
        errors.append("缺少或无法识别结构类型，请说明是平面桁架还是平面刚架")
        structure_type = "plane_truss"

    nodes = _normalize_nodes(parsed_problem.get("nodes", []), errors)
    members = _normalize_members(parsed_problem.get("members", []), nodes, errors)
    loads = _normalize_loads(parsed_problem.get("loads", []), nodes, structure_type, errors)
    supports = _normalize_supports(parsed_problem.get("supports", []), nodes, errors)
    material = _normalize_material(parsed_problem, errors)
    section = _normalize_section(parsed_problem, structure_type, errors)
    dof_labels = ["ux", "uy"] if structure_type == "plane_truss" else ["ux", "uy", "theta"]

    normalized["structure_type"] = structure_type
    normalized["nodes"] = nodes
    normalized["members"] = members
    normalized["loads"] = loads
    normalized["supports"] = supports
    normalized["materials"] = material
    normalized["sections"] = section
    normalized["analysis_model"] = {
        "structure_type": structure_type,
        "dof_per_node": len(dof_labels),
        "dof_labels": dof_labels,
    }

    if errors:
        return normalized, _result(False, errors, warnings)

    return normalized, {
        "passed": True,
        "error_type": None,
        "errors": [],
        "warnings": warnings,
        "clarification_questions": [],
        "checks": {
            "structure_type_valid": True,
            "nodes_present": True,
            "members_present": True,
            "loads_valid": True,
            "supports_valid": True,
            "material_valid": True,
            "section_valid": True,
        },
    }


def _result(passed: bool, errors: List[str], warnings: List[str]) -> Dict[str, Any]:
    return {
        "passed": passed,
        "error_type": None if passed else "invalid_input",
        "errors": errors,
        "warnings": warnings,
        "clarification_questions": [f"请补充或修正：{error}" for error in errors],
        "checks": {
            "structure_type_valid": not any("结构类型" in error for error in errors),
            "nodes_present": not any("节点" in error for error in errors),
            "members_present": not any("杆件" in error or "单元" in error for error in errors),
            "loads_valid": not any("荷载" in error for error in errors),
            "supports_valid": not any("支座" in error for error in errors),
            "material_valid": not any("弹性模量" in error or "材料" in error for error in errors),
            "section_valid": not any("截面" in error or "面积" in error or "惯性矩" in error for error in errors),
        },
    }


def _normalize_structure_type(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip().lower()
    if text in SUPPORTED_STRUCTURE_TYPES:
        return text
    if any(token in text for token in ["beam_plate", "beam-plate", "梁板", "空间梁", "平板壳"]):
        return "space_beam_plate"
    if any(token in text for token in ["frame", "刚架", "钢架", "刚构", "门式"]):
        return "plane_frame"
    if any(token in text for token in ["truss", "桁架", "行架"]):
        return "plane_truss"
    return None


def _validate_mixed_problem(parsed_problem: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    errors: List[str] = []
    warnings: List[str] = []
    normalized = dict(parsed_problem)

    nodes: List[Dict[str, float]] = []
    node_ids = set()
    raw_nodes = parsed_problem.get("nodes")
    if not isinstance(raw_nodes, list) or not raw_nodes:
        errors.append("空间梁-平板壳模型缺少三维节点坐标")
        raw_nodes = []
    for node in raw_nodes:
        try:
            node_id = int(node["id"])
            item = {
                "id": node_id,
                "x": float(node["x"]),
                "y": float(node["y"]),
                "z": float(node["z"]),
            }
        except (KeyError, TypeError, ValueError):
            errors.append(f"三维节点数据不完整或格式错误: {node}")
            continue
        if node_id in node_ids:
            errors.append(f"节点编号重复: {node_id}")
            continue
        node_ids.add(node_id)
        nodes.append(item)

    materials = parsed_problem.get("materials")
    if not isinstance(materials, dict) or not materials:
        errors.append("空间梁-平板壳模型缺少材料注册表")
        materials = {}
    else:
        for name, material in materials.items():
            if not isinstance(material, dict) or _to_float(material.get("E")) is None or float(material.get("E", 0)) <= 0:
                errors.append(f"材料 {name} 缺少正的弹性模量 E")
            nu = _to_float(material.get("nu")) if isinstance(material, dict) else None
            if nu is None or not -1.0 < nu < 0.5:
                errors.append(f"材料 {name} 缺少有效泊松比 nu")

    sections = parsed_problem.get("sections")
    if not isinstance(sections, dict) or not sections:
        errors.append("空间梁-平板壳模型缺少截面注册表")
        sections = {}

    elements: List[Dict[str, Any]] = []
    element_ids = set()
    plate_ids = set()
    raw_elements = parsed_problem.get("elements")
    if not isinstance(raw_elements, list) or not raw_elements:
        errors.append("空间梁-平板壳模型缺少异构单元连接信息")
        raw_elements = []
    for element in raw_elements:
        try:
            element_id = int(element["id"])
            element_type = str(element["type"]).strip().lower()
            node_list = element.get("node_ids") or element.get("nodes")
            node_list = [int(value) for value in node_list]
        except (KeyError, TypeError, ValueError):
            errors.append(f"混合单元数据不完整或格式错误: {element}")
            continue
        if element_id in element_ids:
            errors.append(f"单元编号重复: {element_id}")
            continue
        expected = 2 if element_type == "space_beam" else 4 if element_type == "plate4" else 0
        if not expected:
            errors.append(f"单元 {element_id} 类型不受支持: {element_type}")
            continue
        if len(node_list) != expected or any(node_id not in node_ids for node_id in node_list):
            errors.append(f"单元 {element_id} 的节点数或节点引用无效")
            continue
        material_id = str(element.get("material_id", element.get("material", "")))
        section_id = str(element.get("section_id", element.get("section", "")))
        if material_id not in materials:
            errors.append(f"单元 {element_id} 引用了未知材料 {material_id}")
        if section_id not in sections:
            errors.append(f"单元 {element_id} 引用了未知截面 {section_id}")
        else:
            section = sections[section_id]
            if element_type == "space_beam" and (
                not isinstance(section, dict)
                or any(_to_float(section.get(key)) is None or float(section.get(key, 0)) <= 0 for key in ["A", "Iy", "Iz", "J"])
            ):
                errors.append(f"空间梁截面 {section_id} 需要正的 A、Iy、Iz、J")
            if element_type == "plate4" and (
                not isinstance(section, dict)
                or _to_float(section.get("thickness")) is None
                or float(section.get("thickness", 0)) <= 0
            ):
                errors.append(f"平板壳截面 {section_id} 需要正的厚度 thickness")
        item = dict(element)
        item.update({"id": element_id, "type": element_type, "node_ids": node_list, "material_id": material_id, "section_id": section_id})
        elements.append(item)
        element_ids.add(element_id)
        if element_type == "plate4":
            plate_ids.add(element_id)

    supports: List[Dict[str, Any]] = []
    raw_supports = parsed_problem.get("supports")
    if not isinstance(raw_supports, list) or not raw_supports:
        errors.append("空间梁-平板壳模型缺少支座约束")
        raw_supports = []
    for support in raw_supports:
        try:
            node_id = int(support["node_id"])
        except (KeyError, TypeError, ValueError):
            errors.append(f"支座数据不完整或格式错误: {support}")
            continue
        if node_id not in node_ids:
            errors.append(f"支座引用了不存在的节点 {node_id}")
            continue
        constraints = support.get("constraints")
        if not constraints and str(support.get("type", "")).lower() == "fixed":
            constraints = ["ux", "uy", "uz", "rx", "ry", "rz"]
        if not isinstance(constraints, list) or any(str(label).lower() not in ["ux", "uy", "uz", "rx", "ry", "rz"] for label in constraints):
            errors.append(f"节点 {node_id} 的六自由度约束无效")
            continue
        supports.append({**support, "node_id": node_id, "constraints": [str(label).lower() for label in constraints]})

    loads: List[Dict[str, float]] = []
    for load in parsed_problem.get("loads", []) or []:
        try:
            node_id = int(load["node_id"])
            item = {"node_id": node_id, **{label: float(load.get(label, 0.0)) for label in ["fx", "fy", "fz", "mx", "my", "mz"]}}
        except (KeyError, TypeError, ValueError):
            errors.append(f"节点荷载数据不完整或格式错误: {load}")
            continue
        if node_id not in node_ids:
            errors.append(f"荷载引用了不存在的节点 {node_id}")
            continue
        loads.append(item)

    surface_loads: List[Dict[str, Any]] = []
    for load in parsed_problem.get("surface_loads", []) or []:
        try:
            pressure = float(load["pressure"])
            ids = [int(value) for value in load["element_ids"]]
        except (KeyError, TypeError, ValueError):
            errors.append(f"板面荷载数据不完整或格式错误: {load}")
            continue
        if not ids or any(element_id not in plate_ids for element_id in ids):
            errors.append("板面荷载只能引用已定义的 plate4 单元")
            continue
        surface_loads.append({"element_ids": ids, "pressure": pressure})
    if not loads and not surface_loads:
        errors.append("空间梁-平板壳模型缺少外荷载")

    normalized.update(
        {
            "structure_type": "space_beam_plate",
            "nodes": nodes,
            "elements": elements,
            "materials": materials,
            "sections": sections,
            "supports": supports,
            "loads": loads,
            "surface_loads": surface_loads,
            "analysis_model": {"structure_type": "space_beam_plate", "dof_per_node": 6, "dof_labels": ["ux", "uy", "uz", "rx", "ry", "rz"]},
        }
    )
    if errors:
        return normalized, _result(False, errors, warnings)
    return normalized, {
        "passed": True,
        "error_type": None,
        "errors": [],
        "warnings": warnings,
        "clarification_questions": [],
        "checks": {
            "structure_type_valid": True,
            "nodes_present": True,
            "members_present": True,
            "loads_valid": True,
            "supports_valid": True,
            "material_valid": True,
            "section_valid": True,
            "mixed_element_types": {"space_beam": any(item["type"] == "space_beam" for item in elements), "plate4": any(item["type"] == "plate4" for item in elements)},
        },
    }


def _normalize_nodes(raw_nodes: Any, errors: List[str]) -> List[Dict[str, float]]:
    if not isinstance(raw_nodes, list) or not raw_nodes:
        errors.append("缺少节点坐标信息")
        return []

    seen = set()
    nodes: List[Dict[str, float]] = []
    for node in raw_nodes:
        try:
            node_id = int(node["id"])
            x = float(node["x"])
            y = float(node["y"])
        except (KeyError, TypeError, ValueError):
            errors.append(f"节点数据不完整或格式错误: {node}")
            continue

        if node_id in seen:
            errors.append(f"节点编号重复: {node_id}")
            continue
        seen.add(node_id)
        nodes.append({"id": node_id, "x": x, "y": y})

    return nodes


def _normalize_members(
    raw_members: Any,
    nodes: List[Dict[str, float]],
    errors: List[str],
) -> List[Dict[str, int]]:
    if not isinstance(raw_members, list) or not raw_members:
        errors.append("缺少杆件或单元连接信息")
        return []

    node_map = {int(node["id"]): node for node in nodes}
    seen = set()
    members: List[Dict[str, int]] = []
    for member in raw_members:
        try:
            member_id = int(member["id"])
            node1 = int(member["node1"])
            node2 = int(member["node2"])
        except (KeyError, TypeError, ValueError):
            errors.append(f"杆件数据不完整或格式错误: {member}")
            continue

        if member_id in seen:
            errors.append(f"杆件编号重复: {member_id}")
            continue
        if node1 not in node_map or node2 not in node_map:
            errors.append(f"杆件 {member_id} 引用了不存在的节点")
            continue
        if node1 == node2:
            errors.append(f"杆件 {member_id} 两端节点相同")
            continue

        dx = node_map[node2]["x"] - node_map[node1]["x"]
        dy = node_map[node2]["y"] - node_map[node1]["y"]
        if math.hypot(dx, dy) <= 0:
            errors.append(f"杆件 {member_id} 两端节点重合")
            continue

        seen.add(member_id)
        normalized_member = {"id": member_id, "node1": node1, "node2": node2}
        if member.get("type") is not None:
            normalized_member["type"] = str(member.get("type"))
        if member.get("section_group") is not None:
            normalized_member["section_group"] = str(member.get("section_group"))
        members.append(normalized_member)

    return members


def _normalize_loads(
    raw_loads: Any,
    nodes: List[Dict[str, float]],
    structure_type: str,
    errors: List[str],
) -> List[Dict[str, float]]:
    if not isinstance(raw_loads, list) or not raw_loads:
        errors.append("缺少外荷载信息")
        return []

    node_ids = {int(node["id"]) for node in nodes}
    loads: List[Dict[str, float]] = []
    for load in raw_loads:
        try:
            node_id = int(load["node_id"])
            fx = float(load.get("fx", 0.0))
            fy = float(load.get("fy", 0.0))
            mz = float(load.get("mz", load.get("moment", 0.0))) if structure_type == "plane_frame" else 0.0
        except (KeyError, TypeError, ValueError):
            errors.append(f"荷载数据不完整或格式错误: {load}")
            continue

        if node_id not in node_ids:
            errors.append(f"荷载引用了不存在的节点 {node_id}")
            continue
        loads.append({"node_id": node_id, "fx": fx, "fy": fy, "mz": mz})

    return loads


def _normalize_supports(
    raw_supports: Any,
    nodes: List[Dict[str, float]],
    errors: List[str],
) -> List[Dict[str, str]]:
    if not isinstance(raw_supports, list) or not raw_supports:
        errors.append("缺少支座约束信息")
        return []

    node_ids = {int(node["id"]) for node in nodes}
    supports: List[Dict[str, str]] = []
    for support in raw_supports:
        try:
            node_id = int(support["node_id"])
            support_type = _normalize_support_type(support.get("type"))
        except (KeyError, TypeError, ValueError):
            errors.append(f"支座数据不完整或格式错误: {support}")
            continue

        if node_id not in node_ids:
            errors.append(f"支座引用了不存在的节点 {node_id}")
            continue
        if support_type is None:
            errors.append(f"支座类型不受支持: {support.get('type')}")
            continue
        normalized_support = {"node_id": node_id, "type": support_type}
        constraints = support.get("constraints") or support.get("restrained_dofs")
        if isinstance(constraints, list):
            normalized_support["constraints"] = [str(item) for item in constraints]
        supports.append(normalized_support)

    return supports


def _normalize_support_type(value: Any) -> Optional[str]:
    key = str(value).strip().lower()
    return SUPPORT_ALIASES.get(key) or SUPPORT_ALIASES.get(str(value).strip())


def _normalize_material(parsed_problem: Dict[str, Any], errors: List[str]) -> Dict[str, float]:
    raw = _first_dict(parsed_problem, ["materials", "material"])
    if raw is None:
        errors.append("缺少材料弹性模量 E")
        return {}

    value = _to_float(_first_value(raw, ["E", "elastic_modulus", "modulus", "elastic_modulus_pa"]))
    if value is None or value <= 0:
        errors.append("弹性模量 E 缺失或不是正数")
        return {}
    return {"E": value, "source": "user"}


def _normalize_section(
    parsed_problem: Dict[str, Any],
    structure_type: str,
    errors: List[str],
) -> Dict[str, float]:
    raw = _first_dict(parsed_problem, ["sections", "section"])
    if raw is None:
        errors.append("缺少截面面积 A")
        if structure_type == "plane_frame":
            errors.append("缺少截面惯性矩 I")
        return {}

    grouped = _normalize_grouped_sections(raw)
    if grouped:
        if structure_type == "plane_frame":
            return {"source": "user", "groups": grouped}  # type: ignore[return-value]
        first_group = next(iter(grouped.values()))
        if _to_float(first_group.get("A")) is not None:
            return {"source": "user", "A": float(first_group["A"])}

    section: Dict[str, float] = {"source": "user"}  # type: ignore[assignment]
    area = _to_float(_first_value(raw, ["A", "area", "cross_section_area", "section_area"]))
    if area is None or area <= 0:
        errors.append("截面面积 A 缺失或不是正数")
    else:
        section["A"] = area

    if structure_type == "plane_frame":
        inertia = _to_float(_first_value(raw, ["I", "inertia", "moment_of_inertia", "second_moment_area"]))
        if inertia is None or inertia <= 0:
            errors.append("截面惯性矩 I 缺失或不是正数")
        else:
            section["I"] = inertia

    return section


def _normalize_grouped_sections(raw: Dict[str, Any]) -> Dict[str, Dict[str, float]]:
    group_payload = raw.get("groups") if isinstance(raw.get("groups"), dict) else raw
    groups: Dict[str, Dict[str, float]] = {}
    if isinstance(raw.get("groups"), list):
        iterable = []
        for index, spec in enumerate(raw.get("groups", []), 1):
            if isinstance(spec, dict):
                iterable.append((spec.get("name") or spec.get("group") or f"group_{index}", spec))
    elif isinstance(group_payload, dict):
        iterable = list(group_payload.items())
    else:
        iterable = []
    for name, spec in iterable:
        if not isinstance(spec, dict):
            continue
        area = _to_float(_first_value(spec, ["A", "area", "cross_section_area", "section_area"]))
        inertia = _to_float(_first_value(spec, ["I", "inertia", "moment_of_inertia", "second_moment_area"]))
        if area is not None and area > 0 and inertia is not None and inertia > 0:
            groups[_canonical_section_group_name(str(name), spec)] = {"A": area, "I": inertia}
    return groups


def _canonical_section_group_name(name: str, spec: Dict[str, Any]) -> str:
    text = " ".join(
        [
            name,
            str(spec.get("target", "")),
            str(spec.get("type", "")),
            str(spec.get("description", "")),
        ]
    ).lower()
    if "beam" in text or "梁" in text:
        return "beams"
    story_values = spec.get("stories") or spec.get("levels")
    story_range = spec.get("story_range") or spec.get("level_range")
    if isinstance(story_range, list) and len(story_range) == 2:
        story_values = list(range(int(story_range[0]), int(story_range[1]) + 1))
    stories = {int(item) for item in story_values} if isinstance(story_values, list) else set()
    if "lower" in text or "1_4" in text or stories == {1, 2, 3, 4}:
        return "lower_columns"
    if "upper" in text or "5_8" in text or stories == {5, 6, 7, 8}:
        return "upper_columns"
    return name


def _first_dict(parsed_problem: Dict[str, Any], keys: List[str]) -> Optional[Dict[str, Any]]:
    for key in keys:
        value = parsed_problem.get(key)
        if isinstance(value, dict):
            return value
        if isinstance(value, list) and value and isinstance(value[0], dict):
            return value[0]
    return None


def _first_value(raw: Dict[str, Any], keys: List[str]) -> Any:
    for key in keys:
        if key in raw:
            return raw[key]
    return None


def _to_float(value: Any) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
