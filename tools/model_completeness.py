"""Completeness diagnostics for structural model drafts."""
from __future__ import annotations

from typing import Any, Dict, List


def diagnose_model_draft(
    draft: Dict[str, Any],
    errors: List[str] | None = None,
    validation: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """Build a machine-readable diagnostic for the clarification prompt."""
    errors = list(errors or [])
    validation = validation or {}
    errors.extend(validation.get("errors", []) or [])

    missing_items = _missing_items_from_errors(errors)
    include_llm_questions = bool(errors) or not validation.get("passed", False)
    if include_llm_questions and draft.get("clarification_questions"):
        for question in draft.get("clarification_questions", []):
            missing_items.append(
                {
                    "category": "llm_detected_ambiguity",
                    "field": "clarification_questions",
                    "reason": str(question),
                    "required_user_input": str(question),
                }
            )

    return {
        "can_build_final_json": not missing_items,
        "recognized_summary": _recognized_summary(draft),
        "missing_items": missing_items,
        "blocking_reasons": [item["reason"] for item in missing_items],
        "internal_field_paths": [item["field"] for item in missing_items],
        "raw_errors": errors,
    }


def fallback_clarification_questions(diagnostic: Dict[str, Any]) -> List[str]:
    """Generate concise fallback questions if the LLM clarification pass fails."""
    questions = []
    for item in diagnostic.get("missing_items", [])[:4]:
        required = item.get("required_user_input") or item.get("reason")
        if required:
            questions.append(str(required))
    if not questions:
        questions.append("请补充结构类型、几何尺寸、构件连接、支座、荷载、材料和截面等必要信息。")
    return questions


def _missing_items_from_errors(errors: List[str]) -> List[Dict[str, str]]:
    missing = []
    for error in errors:
        text = str(error)
        category = _category_for_error(text)
        missing.append(
            {
                "category": category,
                "field": _field_for_error(text, category),
                "reason": text,
                "required_user_input": _required_input_for_category(category, text),
            }
        )
    return missing


def _category_for_error(text: str) -> str:
    if "结构类型" in text:
        return "structure_type"
    if "坐标" in text or "节点" in text and "引用" not in text:
        return "geometry"
    if "杆件" in text or "构件" in text or "拓扑" in text or "单元" in text:
        return "topology"
    if "支座" in text or "约束" in text:
        return "supports"
    if "荷载" in text:
        return "loads"
    if "弹性模量" in text or "材料" in text:
        return "materials"
    if "截面" in text or "面积" in text or "惯性矩" in text:
        return "sections"
    return "general"


def _field_for_error(text: str, category: str) -> str:
    if category == "geometry":
        return "geometry_spec"
    if category == "topology":
        return "topology_spec"
    if category == "supports":
        return "support_spec"
    if category == "loads":
        return "load_spec"
    if category == "materials":
        return "materials.E"
    if category == "sections":
        if "惯性矩" in text:
            return "sections.I"
        return "sections.A"
    return category


def _required_input_for_category(category: str, text: str) -> str:
    if category == "geometry":
        return "请补充节点坐标，或说明横向/竖向的坐标序列、间距序列或统一间距。"
    if category == "topology":
        return "请补充构件连接关系，或说明水平杆、竖杆、斜腹杆、梁柱等构件的生成规则。"
    if category == "supports":
        return "请补充支座所在节点和约束类型；刚架固结支座需明确是否约束转角。"
    if category == "loads":
        return "请补充荷载作用节点或范围、方向、大小和单位。"
    if category == "materials":
        return "请补充材料弹性模量 E。"
    if category == "sections":
        return "请补充截面参数；桁架需要 A，刚架需要 A 和 I，空间梁需要 A、Iy、Iz、J 与剪切参数，平板壳需要厚度。"
    if category == "structure_type":
        return "请说明结构类型：平面桁架、平面刚架或空间梁—平板壳混合结构。"
    return text


def _recognized_summary(draft: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "structure_type": draft.get("structure_type"),
        "geometry_keys": sorted(list((draft.get("geometry_spec") or {}).keys())),
        "topology_keys": sorted(list((draft.get("topology_spec") or {}).keys())),
        "support_keys": sorted(list((draft.get("support_spec") or {}).keys())),
        "load_keys": sorted(list((draft.get("load_spec") or {}).keys())),
        "materials_keys": sorted(list((draft.get("materials") or {}).keys())),
        "sections_keys": sorted(list((draft.get("sections") or {}).keys())),
    }
