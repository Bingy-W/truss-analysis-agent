"""Utilities for normalizing LLM-extracted structural model drafts.

The draft is an intermediate representation used inside the parse node. It is
not consumed by downstream analysis nodes; complete drafts are expanded into
the existing parsed_problem JSON shape before planning and solving.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


def normalize_model_draft(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize either a draft JSON or a legacy final-model JSON."""
    if not isinstance(raw, dict):
        return {"draft_version": "structural_model_draft_v1"}

    if _looks_like_final_model(raw):
        return _draft_from_final_model(raw)

    draft: Dict[str, Any] = dict(raw)
    draft["draft_version"] = draft.get("draft_version", "structural_model_draft_v1")
    draft["structure_type"] = _normalize_structure_type(draft.get("structure_type"))
    draft["geometry_spec"] = _first_dict(draft, ["geometry_spec", "geometry_rule", "geometry"]) or {}
    draft["topology_spec"] = _first_dict(draft, ["topology_spec", "member_rules", "topology"]) or {}
    draft["support_spec"] = _normalize_spec_block(draft, "support_spec", "supports")
    draft["load_spec"] = _normalize_spec_block(draft, "load_spec", "loads")
    draft["materials"] = _first_dict(draft, ["materials", "material"]) or {}
    draft["sections"] = _first_dict(draft, ["sections", "section"]) or {}
    draft["clarification_questions"] = _list_strings(draft.get("clarification_questions", []))
    return draft


def _draft_from_final_model(raw: Dict[str, Any]) -> Dict[str, Any]:
    structure_type = _normalize_structure_type(raw.get("structure_type"))
    if structure_type == "space_beam_plate":
        return {
            "draft_version": "structural_model_draft_v1",
            "structure_type": structure_type,
            "final_model": dict(raw),
            "geometry_spec": {"nodes": raw.get("nodes", [])},
            "topology_spec": {"elements": raw.get("elements", [])},
            "support_spec": {"supports": raw.get("supports", [])},
            "load_spec": {
                "loads": raw.get("loads", []),
                "surface_loads": raw.get("surface_loads", []),
            },
            "materials": raw.get("materials") or {},
            "sections": raw.get("sections") or {},
            "clarification_needed": raw.get("clarification_needed", False),
            "clarification_questions": _list_strings(raw.get("clarification_questions", [])),
        }
    members = raw.get("members")
    if members is None and "elements" in raw:
        members = raw.get("elements")
    return {
        "draft_version": "structural_model_draft_v1",
        "structure_type": structure_type,
        "geometry_spec": {"nodes": raw.get("nodes", [])},
        "topology_spec": {"members": members or []},
        "support_spec": {"supports": raw.get("supports", [])},
        "load_spec": {"loads": raw.get("loads", [])},
        "materials": raw.get("materials") or raw.get("material") or {},
        "sections": raw.get("sections") or raw.get("section") or {},
        "clarification_needed": raw.get("clarification_needed", False),
        "clarification_questions": _list_strings(raw.get("clarification_questions", [])),
    }


def _looks_like_final_model(raw: Dict[str, Any]) -> bool:
    return any(key in raw for key in ["nodes", "members", "elements", "loads", "supports"])


def _normalize_spec_block(draft: Dict[str, Any], block_key: str, legacy_key: str) -> Dict[str, Any]:
    block = _first_dict(draft, [block_key])
    if block is not None:
        return block
    value = draft.get(legacy_key)
    if isinstance(value, list):
        return {legacy_key: value}
    return {}


def _normalize_structure_type(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip().lower()
    if text in {"plane_truss", "plane_frame", "space_beam_plate"}:
        return text
    if any(token in text for token in ["beam_plate", "beam-plate", "梁板", "空间梁", "平板壳"]):
        return "space_beam_plate"
    if any(token in text for token in ["frame", "刚架", "钢架", "刚构"]):
        return "plane_frame"
    if any(token in text for token in ["truss", "桁架", "行架"]):
        return "plane_truss"
    return None


def _first_dict(payload: Dict[str, Any], keys: List[str]) -> Optional[Dict[str, Any]]:
    for key in keys:
        value = payload.get(key)
        if isinstance(value, dict):
            return value
    return None


def _list_strings(value: Any) -> List[str]:
    if not isinstance(value, list):
        return []
    return [str(item) for item in value if str(item).strip()]
