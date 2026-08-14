"""Expand complete StructuralModelDraft objects into parsed_problem JSON."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple


def expand_model_draft(draft: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """Return (parsed_problem, errors)."""
    errors: List[str] = []
    structure_type = draft.get("structure_type")
    if structure_type == "space_beam_plate":
        final_model = draft.get("final_model")
        if isinstance(final_model, dict):
            model = dict(final_model)
            model["structure_type"] = "space_beam_plate"
            return model, errors
        errors.append("空间梁-平板壳模型需要显式三维节点和异构单元列表")
        return {"structure_type": "space_beam_plate"}, errors
    if structure_type not in {"plane_truss", "plane_frame"}:
        errors.append("缺少或无法识别结构类型")
        structure_type = "plane_truss"

    nodes = _expand_nodes(draft.get("geometry_spec", {}), errors)
    members = _expand_members(structure_type, draft.get("topology_spec", {}), nodes, draft.get("sections") or {}, errors)
    supports = _expand_supports(draft.get("support_spec", {}), nodes, errors)
    loads = _expand_loads(draft.get("load_spec", {}), nodes, errors)

    model = {
        "structure_type": structure_type,
        "nodes": nodes,
        "members": members,
        "supports": supports,
        "loads": loads,
        "materials": draft.get("materials") or {},
        "sections": draft.get("sections") or {},
    }
    return model, errors


def _expand_nodes(geometry: Dict[str, Any], errors: List[str]) -> List[Dict[str, float]]:
    explicit_nodes = geometry.get("nodes")
    if isinstance(explicit_nodes, list) and explicit_nodes:
        expected_node_count = _expected_node_count(geometry)
        if expected_node_count is None or len(explicit_nodes) == expected_node_count:
            nodes = []
            for node in explicit_nodes:
                try:
                    nodes.append({"id": int(node["id"]), "x": float(node["x"]), "y": float(node["y"])})
                except (KeyError, TypeError, ValueError):
                    errors.append(f"节点数据不完整或格式错误: {node}")
            return nodes

    x_coords = _coordinates_from_geometry(
        geometry,
        count_keys=["span_count", "bay_count", "grid_x_count"],
        uniform_keys=["span_length", "bay_width", "grid_x_spacing"],
        list_keys=["span_lengths", "bay_widths", "x_spacing"],
        coordinate_keys=["x_coordinates", "x_coords"],
        errors=errors,
        axis_name="横向",
    )
    y_coords = _coordinates_from_geometry(
        geometry,
        count_keys=["level_count", "story_count", "grid_y_count"],
        uniform_keys=["level_height", "story_height", "grid_y_spacing"],
        list_keys=["level_heights", "story_heights", "y_spacing"],
        coordinate_keys=["y_coordinates", "y_coords", "elevations"],
        errors=errors,
        axis_name="竖向",
    )

    if not x_coords or not y_coords:
        return []

    expected_node_count = _expected_node_count(geometry)
    if expected_node_count and len(x_coords) > 1 and len(x_coords) * len(y_coords) != expected_node_count:
        expected_rows = expected_node_count // len(x_coords)
        if expected_node_count % len(x_coords) == 0 and expected_rows >= 2:
            uniform_y = _to_float(_first_value(geometry, ["level_height", "story_height", "grid_y_spacing"]))
            if uniform_y is not None and uniform_y > 0:
                y_coords = [index * uniform_y for index in range(expected_rows)]

    nodes: List[Dict[str, float]] = []
    node_id = 1
    for level, y in enumerate(y_coords):
        for col, x in enumerate(x_coords):
            nodes.append({"id": node_id, "x": float(x), "y": float(y)})
            node_id += 1
    return nodes


def _coordinates_from_geometry(
    geometry: Dict[str, Any],
    count_keys: List[str],
    uniform_keys: List[str],
    list_keys: List[str],
    coordinate_keys: List[str],
    errors: List[str],
    axis_name: str,
) -> List[float]:
    explicit = _first_value(geometry, coordinate_keys)
    if isinstance(explicit, list) and len(explicit) >= 2:
        try:
            return [float(value) for value in explicit]
        except (TypeError, ValueError):
            errors.append(f"{axis_name}坐标序列包含非数字值")
            return []

    spacings = _first_value(geometry, list_keys)
    if isinstance(spacings, list) and spacings:
        try:
            return _cumulative([float(value) for value in spacings])
        except (TypeError, ValueError):
            errors.append(f"{axis_name}间距序列包含非数字值")
            return []

    count = _to_int(_first_value(geometry, count_keys))
    uniform = _to_float(_first_value(geometry, uniform_keys))
    if count is not None and uniform is not None and count > 0 and uniform > 0:
        return [index * uniform for index in range(count + 1)]

    errors.append(f"缺少{axis_name}坐标生成规则，请补充坐标序列、间距序列或统一间距")
    return []


def _expected_node_count(geometry: Dict[str, Any]) -> Optional[int]:
    explicit = _to_int(_first_value(geometry, ["node_count", "total_node_count", "expected_node_count"]))
    if explicit is not None:
        return explicit
    span_count = _to_int(_first_value(geometry, ["span_count", "bay_count", "grid_x_count"]))
    level_count = _to_int(_first_value(geometry, ["level_count", "story_count", "grid_y_count"]))
    if span_count is not None and level_count is not None and span_count > 0 and level_count > 0:
        return (span_count + 1) * (level_count + 1)
    return None


def _expand_members(
    structure_type: str,
    topology: Dict[str, Any],
    nodes: List[Dict[str, float]],
    sections: Dict[str, Any],
    errors: List[str],
) -> List[Dict[str, int]]:
    explicit = topology.get("members") or topology.get("elements")
    if isinstance(explicit, list) and explicit:
        members = []
        for index, member in enumerate(explicit, 1):
            try:
                members.append(
                    {
                        "id": int(member.get("id", index)),
                        "node1": int(member["node1"]),
                        "node2": int(member["node2"]),
                    }
                )
            except (KeyError, TypeError, ValueError):
                errors.append(f"构件数据不完整或格式错误: {member}")
        return members

    if not nodes:
        errors.append("缺少节点信息，无法生成构件连接")
        return []

    nx, ny = _infer_grid_shape(nodes)
    if nx <= 1 or ny <= 1:
        errors.append("缺少显式构件连接，且无法从节点推断规则网格")
        return []

    if structure_type == "plane_frame":
        return _frame_grid_members(nx, ny, topology, sections, errors)
    return _truss_grid_members(nx, ny, topology, errors)


def _truss_grid_members(nx: int, ny: int, topology: Dict[str, Any], errors: List[str]) -> List[Dict[str, int]]:
    horizontal = _truthy_rule(topology, ["horizontal", "horizontal_members"])
    vertical = _truthy_rule(topology, ["vertical", "vertical_members"])
    diagonal = topology.get("diagonal") or topology.get("diagonal_members") or {}

    if not horizontal and not vertical and not diagonal:
        errors.append("缺少杆件拓扑规则，请说明水平杆、竖杆和斜腹杆如何布置")
        return []

    members: List[Dict[str, int]] = []

    def nid(level: int, col: int) -> int:
        return level * nx + col + 1

    def add(n1: int, n2: int) -> None:
        members.append({"id": len(members) + 1, "node1": n1, "node2": n2})

    if horizontal:
        for level in range(ny):
            for col in range(nx - 1):
                add(nid(level, col), nid(level, col + 1))

    if vertical:
        for level in range(ny - 1):
            for col in range(nx):
                add(nid(level, col), nid(level + 1, col))

    if isinstance(diagonal, dict) and diagonal:
        _add_diagonal_members(members, nid, nx, ny, diagonal)

    return members


def _add_diagonal_members(members: List[Dict[str, int]], nid, nx: int, ny: int, diagonal: Dict[str, Any]) -> None:
    pattern = str(diagonal.get("pattern") or diagonal.get("type") or "none").lower()
    if pattern in {"none", "no", "false"}:
        return

    level_specs = diagonal.get("levels")
    if isinstance(level_specs, list) and any(isinstance(item, dict) for item in level_specs):
        for spec in level_specs:
            if not isinstance(spec, dict):
                continue
            levels = _levels_from_spec(spec, ny)
            cols = _columns_from_spec(spec.get("columns"), nx)
            direction = _diagonal_direction(spec, default=_diagonal_direction(diagonal, default="by_parity"))
            for level in levels:
                for col in cols:
                    _add_diagonal_cell(members, nid, nx, ny, level, col, direction)
        return

    levels = diagonal.get("levels")
    if not isinstance(levels, list):
        levels = list(range(ny - 1))
    else:
        levels = _levels_from_spec({"levels": levels}, ny)
    cols = diagonal.get("columns")
    cols = _columns_from_spec(cols, nx)

    direction = _diagonal_direction(diagonal, default="lower_left_to_upper_right")
    for level in levels:
        for col in cols:
            _add_diagonal_cell(members, nid, nx, ny, level, col, direction)


def _add_diagonal_cell(members: List[Dict[str, int]], nid, nx: int, ny: int, level: int, col: int, direction: str) -> None:
    if level < 0 or level >= ny - 1 or col < 0 or col >= nx - 1:
        return
    if direction in {"lower_right_to_upper_left", "right_to_left", "\\", "backslash"}:
        n1, n2 = nid(level, col + 1), nid(level + 1, col)
    elif direction in {"alternating", "alternate", "by_parity", "col_level_parity"}:
        if (level + col) % 2 == 0:
            n1, n2 = nid(level, col), nid(level + 1, col + 1)
        else:
            n1, n2 = nid(level, col + 1), nid(level + 1, col)
    else:
        n1, n2 = nid(level, col), nid(level + 1, col + 1)
    members.append({"id": len(members) + 1, "node1": n1, "node2": n2})


def _frame_grid_members(nx: int, ny: int, topology: Dict[str, Any], sections: Dict[str, Any], errors: List[str]) -> List[Dict[str, int]]:
    columns = _truthy_rule(topology, ["columns", "column_members"])
    beams = _truthy_rule(topology, ["beams", "beam_members"])
    if not columns and not beams:
        errors.append("缺少刚架梁柱拓扑规则，请说明柱和梁如何连接")
        return []

    members: List[Dict[str, int]] = []

    def nid(level: int, col: int) -> int:
        return level * nx + col + 1

    section_groups = _section_groups(sections)

    def add(n1: int, n2: int, member_type: str, story: int) -> None:
        member = {"id": len(members) + 1, "node1": n1, "node2": n2, "type": member_type}
        section_group = _section_group_for_member(member_type, story, section_groups)
        if section_group:
            member["section_group"] = section_group
        members.append(member)

    if columns:
        for level in range(ny - 1):
            for col in range(nx):
                add(nid(level, col), nid(level + 1, col), "column", level + 1)

    if beams:
        beam_levels = _beam_levels(topology, ny)
        for level in beam_levels:
            for col in range(nx - 1):
                add(nid(level, col), nid(level, col + 1), "beam", level)

    return members


def _expand_supports(support_spec: Dict[str, Any], nodes: List[Dict[str, float]], errors: List[str]) -> List[Dict[str, Any]]:
    supports = support_spec.get("supports")
    if not isinstance(supports, list) or not supports:
        errors.append("缺少支座约束信息")
        return []
    expanded = []
    for support in supports:
        if not isinstance(support, dict):
            errors.append(f"支座数据不完整或格式错误: {support}")
            continue
        node_ids = _support_node_ids(support, nodes)
        if not node_ids:
            errors.append(f"支座节点不明确: {support}")
            continue
        for node_id in node_ids:
            item = {"node_id": node_id, "type": _support_type(support.get("type"))}
            dofs = support.get("constraints") or support.get("restrained_dofs") or support.get("constrained_dofs")
            if isinstance(dofs, list):
                item["constraints"] = [str(dof) for dof in dofs]
            expanded.append(item)
    return expanded


def _expand_loads(load_spec: Dict[str, Any], nodes: List[Dict[str, float]], errors: List[str]) -> List[Dict[str, float]]:
    loads = load_spec.get("loads")
    if isinstance(loads, list) and loads:
        return _normalize_load_entries(loads)
    rules = load_spec.get("rules") or load_spec.get("load_rules")
    if isinstance(rules, list) and rules and nodes:
        expanded = _expand_load_rules(rules, nodes)
        if expanded:
            return expanded
    errors.append("缺少外荷载信息")
    return []


def _expand_load_rules(rules: List[Dict[str, Any]], nodes: List[Dict[str, float]]) -> List[Dict[str, float]]:
    loads: List[Dict[str, float]] = []
    max_y = max(float(node["y"]) for node in nodes)
    nx, ny = _infer_grid_shape(nodes)
    for rule in rules:
        if not isinstance(rule, dict):
            continue
        sub_rules = rule.get("sub_rules")
        if isinstance(sub_rules, list) and sub_rules:
            loads.extend(_expand_load_rules(sub_rules, nodes))
            continue
        frame_loads = _expand_frame_floor_load_rule(rule, nx, ny)
        if frame_loads:
            loads.extend(frame_loads)
            continue

        selected = _select_rule_nodes(rule, nodes, max_y)
        for node in selected:
            col = selected.index(node)
            fx = _load_value(_case_value(rule, "fx"), col, node)
            fy = _load_value(_case_value(rule, "fy"), col, node)
            mz = _load_value(_case_value(rule, "mz"), col, node)
            item = {"node_id": int(node["id"]), "fx": float(fx or 0.0), "fy": float(fy or 0.0)}
            if mz is not None:
                item["mz"] = float(mz)
            loads.append(item)
    return loads


def _load_value(value: Any, col: int, node: Dict[str, Any]) -> Optional[float]:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, dict):
        if "default" in value:
            result = float(value["default"])
            for item in value.get("by_col", []):
                cols = item.get("cols", [])
                if col in cols:
                    result = float(item["value"])
            return result
    return None


def _infer_grid_shape(nodes: List[Dict[str, float]]) -> Tuple[int, int]:
    xs = sorted({float(node["x"]) for node in nodes})
    ys = sorted({float(node["y"]) for node in nodes})
    if len(xs) * len(ys) != len(nodes):
        return 0, 0
    return len(xs), len(ys)


def _truthy_rule(payload: Dict[str, Any], keys: List[str]) -> bool:
    value = _first_value(payload, keys)
    if isinstance(value, bool):
        return value
    if isinstance(value, dict):
        if any(value.get(key) is True for key in ["all", "all_levels", "all_columns", "enabled"]):
            return True
        pattern = str(value.get("pattern") or value.get("type") or value.get("description") or "").lower()
        if any(token in pattern for token in ["all", "full", "adjacent", "connectivity", "全"]):
            return True
        if _to_int(value.get("count")):
            return True
        return bool(value) and str(value.get("pattern")).lower() not in {"none", "null", "false"}
    if isinstance(value, list):
        return bool(value)
    if value is None:
        return False
    return str(value).strip().lower() in {"all_adjacent", "all", "true", "yes", "全部", "全连", "full", "full_connect_adjacent", "full_connectivity"}


def _cumulative(spacings: List[float]) -> List[float]:
    coords = [0.0]
    total = 0.0
    for spacing in spacings:
        total += spacing
        coords.append(total)
    return coords


def _first_value(payload: Dict[str, Any], keys: List[str]) -> Any:
    for key in keys:
        if key in payload:
            return payload[key]
    return None


def _to_float(value: Any) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_int(value: Any) -> Optional[int]:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _levels_from_spec(spec: Dict[str, Any], ny: int) -> List[int]:
    raw_range = spec.get("level_range") or spec.get("story_range")
    if isinstance(raw_range, list) and len(raw_range) == 2:
        start = _to_int(raw_range[0])
        end = _to_int(raw_range[1])
        if start is not None and end is not None:
            return [level for level in range(start, end + 1) if 0 <= level < ny - 1]

    raw_levels = spec.get("levels") or spec.get("stories")
    if isinstance(raw_levels, list):
        levels = []
        for item in raw_levels:
            level = _to_int(item)
            if level is not None and 0 <= level < ny - 1:
                levels.append(level)
        return levels

    level = _to_int(spec.get("level") or spec.get("story"))
    if level is not None and 0 <= level < ny - 1:
        return [level]
    return list(range(ny - 1))


def _columns_from_spec(raw: Any, nx: int) -> List[int]:
    if isinstance(raw, list):
        cols = []
        for item in raw:
            col = _to_int(item)
            if col is not None and 0 <= col < nx - 1:
                cols.append(col)
        return cols
    text = str(raw or "all").strip().lower()
    if text in {"even", "偶数", "偶数跨"}:
        return list(range(0, nx - 1, 2))
    if text in {"odd", "奇数", "奇数跨"}:
        return list(range(1, nx - 1, 2))
    return list(range(nx - 1))


def _diagonal_direction(payload: Dict[str, Any], default: str) -> str:
    direction = str(payload.get("direction") or payload.get("start_direction") or "").strip().lower()
    pattern = str(payload.get("pattern") or payload.get("type") or "").strip().lower()
    text = direction or pattern
    if text in {"/", "lower_left_to_upper_right", "left_bottom_to_right_top", "左下到右上"}:
        return "lower_left_to_upper_right"
    if text in {"\\", "lower_right_to_upper_left", "right_bottom_to_left_top", "左上到右下", "右下到左上"}:
        return "lower_right_to_upper_left"
    if any(token in text for token in ["alternating", "alternate", "parity", "交替", "奇偶"]):
        return "by_parity"
    return default


def _beam_levels(topology: Dict[str, Any], ny: int) -> List[int]:
    raw = topology.get("beam_levels")
    if isinstance(raw, list):
        levels = []
        for item in raw:
            level = _to_int(item)
            if level is not None and 0 <= level < ny:
                levels.append(level)
        if levels:
            return levels
    return list(range(1, ny))


def _section_groups(sections: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    groups = sections.get("groups") if isinstance(sections, dict) else None
    if isinstance(groups, dict):
        return {_canonical_section_group_name(str(key), value): value for key, value in groups.items() if isinstance(value, dict)}
    if isinstance(groups, list):
        normalized = {}
        for index, spec in enumerate(groups, 1):
            if isinstance(spec, dict):
                name = str(spec.get("name") or spec.get("group") or f"group_{index}")
                normalized[_canonical_section_group_name(name, spec)] = spec
        return normalized
    if isinstance(sections, dict):
        return {_canonical_section_group_name(str(key), value): value for key, value in sections.items() if isinstance(value, dict)}
    return {}


def _section_group_for_member(member_type: str, story: int, groups: Dict[str, Dict[str, Any]]) -> Optional[str]:
    if not groups:
        return None
    if member_type == "beam" and "beams" in groups:
        return "beams"
    if member_type == "column":
        for name, spec in groups.items():
            if "beam" in name:
                continue
            levels = spec.get("levels") or spec.get("stories")
            if isinstance(levels, list) and story in {_to_int(item) for item in levels}:
                return name
        if "lower_columns" in groups and story <= 4:
            return "lower_columns"
        if "upper_columns" in groups and story >= 5:
            return "upper_columns"
    return None


def _canonical_section_group_name(name: str, spec: Dict[str, Any]) -> str:
    text = " ".join([name, str(spec.get("target", "")), str(spec.get("type", "")), str(spec.get("description", ""))]).lower()
    if "beam" in text or "梁" in text:
        return "beams"
    levels = spec.get("levels") or spec.get("stories")
    story_range = spec.get("story_range") or spec.get("level_range")
    if isinstance(story_range, list) and len(story_range) == 2:
        levels = list(range(int(story_range[0]), int(story_range[1]) + 1))
    level_set = {int(item) for item in levels} if isinstance(levels, list) else set()
    if "lower" in text or "1_4" in text or level_set == {1, 2, 3, 4}:
        return "lower_columns"
    if "upper" in text or "5_8" in text or level_set == {5, 6, 7, 8}:
        return "upper_columns"
    return name


def _support_node_ids(support: Dict[str, Any], nodes: List[Dict[str, float]]) -> List[int]:
    raw_nodes = support.get("nodes") or support.get("node_ids")
    if isinstance(raw_nodes, list):
        node_ids = []
        for item in raw_nodes:
            node_id = _to_int(item)
            if node_id is not None:
                node_ids.append(node_id)
        return node_ids

    node_id = _to_int(support.get("node_id") or support.get("id") or support.get("node"))
    if node_id is not None:
        return [node_id]

    node_text = str(support.get("node") or support.get("location") or "")
    located = _node_id_from_location(node_text, nodes)
    return [located] if located is not None else []


def _node_id_from_location(text: str, nodes: List[Dict[str, float]]) -> Optional[int]:
    if not text or not nodes:
        return None
    lower = text.lower()
    min_x = min(float(node["x"]) for node in nodes)
    max_x = max(float(node["x"]) for node in nodes)
    min_y = min(float(node["y"]) for node in nodes)
    max_y = max(float(node["y"]) for node in nodes)
    x = min_x if any(token in lower for token in ["left", "左"]) else max_x if any(token in lower for token in ["right", "右"]) else None
    y = min_y if any(token in lower for token in ["bottom", "base", "下", "底"]) else max_y if any(token in lower for token in ["top", "上", "顶"]) else None
    if x is None or y is None:
        return None
    for node in nodes:
        if float(node["x"]) == x and float(node["y"]) == y:
            return int(node["id"])
    return None


def _support_type(value: Any) -> str:
    text = str(value or "").strip().lower()
    if text in {"roller_vertical", "vertical_roller", "roller-y", "roller_y", "竖向滚支", "竖向滚动支座"}:
        return "roller"
    if text in {"fixed", "fix", "固结", "固定", "固定支座"}:
        return "fixed"
    if text in {"pinned", "pin", "hinged", "铰支", "铰支座", "铰接"}:
        return "pinned"
    if "roller" in text or "滚" in text:
        return "roller"
    return str(value or "")


def _normalize_load_entries(loads: List[Dict[str, Any]]) -> List[Dict[str, float]]:
    normalized = []
    for load in loads:
        if not isinstance(load, dict):
            continue
        node_id = _to_int(load.get("node_id") or load.get("node"))
        if node_id is None:
            continue
        item = {
            "node_id": node_id,
            "fx": float(_case_value(load, "fx") or 0.0),
            "fy": float(_case_value(load, "fy") or 0.0),
        }
        mz = _case_value(load, "mz") or load.get("moment")
        if mz is not None:
            item["mz"] = float(mz)
        normalized.append(item)
    return normalized


def _select_rule_nodes(rule: Dict[str, Any], nodes: List[Dict[str, float]], max_y: float) -> List[Dict[str, float]]:
    ids = rule.get("node_ids") or rule.get("target_nodes") or rule.get("nodes") or _parse_node_ids_from_text(str(rule.get("range") or rule.get("target") or rule.get("node_range") or ""))
    if isinstance(ids, list) and ids:
        wanted = {_to_int(item) for item in ids}
        return [node for node in nodes if int(node["id"]) in wanted]

    node_range = str(rule.get("node_range") or rule.get("target") or rule.get("range") or "").lower()
    if any(token in node_range for token in ["top_internal", "top_inner", "顶层内部"]):
        top_nodes = sorted([node for node in nodes if float(node["y"]) == max_y], key=lambda item: item["x"])
        selected = top_nodes[1:-1]
        left_count = _count_after_word(node_range, "左")
        right_count = _count_after_word(node_range, "右")
        if left_count:
            return selected[:left_count]
        if right_count:
            return selected[-right_count:]
        return selected
    return []


def _parse_node_ids_from_text(text: str) -> List[int]:
    match = re.search(r"(\d+)\s*[-~至到]\s*(\d+)", text)
    if match:
        start = int(match.group(1))
        end = int(match.group(2))
        return list(range(min(start, end), max(start, end) + 1))
    return [int(item) for item in re.findall(r"\b\d+\b", text)]


def _count_after_word(text: str, word: str) -> Optional[int]:
    match = re.search(word + r"\s*(\d+)", text)
    return int(match.group(1)) if match else None


def _expand_frame_floor_load_rule(rule: Dict[str, Any], nx: int, ny: int) -> List[Dict[str, float]]:
    text = " ".join(str(rule.get(key, "")) for key in ["target", "type", "description", "distribution"]).lower()
    has_floor_keys = any(key in rule for key in ["story_range", "floor_range", "levels", "stories", "fy_edge", "fy_middle", "edge_fy", "middle_fy", "vertical_edge", "vertical_middle"])
    if not has_floor_keys and not any(token in text for token in ["floor", "story", "level", "楼层", "每层"]):
        return []
    if nx <= 1 or ny <= 1:
        return []

    stories = _story_values(rule, ny)
    fx_rule = _case_value(rule, "fx") or rule.get("fx_formula") or rule.get("horizontal_formula")
    fy_edge = _case_value(rule, "fy_edge") or rule.get("edge_fy") or rule.get("vertical_edge")
    fy_middle = _case_value(rule, "fy_middle") or rule.get("middle_fy") or rule.get("vertical_middle")
    if fx_rule is None or fy_edge is None or fy_middle is None:
        return []

    loads = []
    for story in stories:
        if story <= 0 or story >= ny:
            continue
        fx = _story_value(fx_rule, story)
        for col in range(nx):
            node_id = story * nx + col + 1
            fy = float(fy_edge if col in {0, nx - 1} else fy_middle)
            loads.append({"node_id": node_id, "fx": fx, "fy": fy, "mz": 0.0})
    return loads


def _story_values(rule: Dict[str, Any], ny: int) -> List[int]:
    raw_range = rule.get("story_range") or rule.get("floor_range") or rule.get("level_range")
    if isinstance(raw_range, list) and len(raw_range) == 2:
        start = _to_int(raw_range[0])
        end = _to_int(raw_range[1])
        if start is not None and end is not None:
            return list(range(start, end + 1))
    raw = rule.get("levels") or rule.get("stories")
    if isinstance(raw, list) and raw:
        return [int(item) for item in raw if _to_int(item) is not None]
    return list(range(1, ny))


def _story_value(value: Any, story: int) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, dict):
        if "formula" in value:
            return _story_value(value["formula"], story)
        if "per_story" in value:
            return float(value["per_story"]) * story
        if "default" in value:
            return float(value["default"])
    text = str(value)
    match = re.search(r"([-+]?\d+(?:\.\d+)?)\s*\*?\s*(?:s|story|层)", text.lower())
    if match:
        return float(match.group(1)) * story
    numeric = _to_float(value)
    return float(numeric or 0.0)


def _case_value(payload: Dict[str, Any], key: str) -> Any:
    for candidate in [key, key.upper(), key.capitalize()]:
        if candidate in payload:
            return payload[candidate]
    return None
