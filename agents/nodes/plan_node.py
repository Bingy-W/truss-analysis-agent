"""
求解方案规划节点
"""
import json
from typing import Dict, Any
from langchain_core.messages import HumanMessage, SystemMessage
from prompts.system_prompts import SYSTEM_PROMPT, PLAN_PROMPT
from tools.json_utils import extract_json_object
from tools.terminal_display import display_plan


def plan_solution_node(state: Dict[str, Any], llm) -> Dict[str, Any]:
    """
    制定杆系结构分析求解方案
    
    Args:
        state: 当前状态
        llm: 语言模型
        
    Returns:
        更新后的状态
    """
    parsed_problem = state.get("parsed_problem", {})
    error_feedback = state.get("error_feedback", "")
    retry_count = state.get("retry_count", 0)
    
    # 计算节点数和杆件数
    node_count = len(parsed_problem.get("nodes", []))
    member_count = len(parsed_problem.get("members", parsed_problem.get("elements", [])))
    structure_type = parsed_problem.get("structure_type", "plane_truss")
    dof_per_node = 6 if structure_type == "space_beam_plate" else 3 if structure_type == "plane_frame" else 2
    total_dof = node_count * dof_per_node

    # 构建错误反馈提示
    feedback_text = ""
    if error_feedback:
        feedback_payload = error_feedback
        if not isinstance(error_feedback, str):
            feedback_payload = json.dumps(error_feedback, indent=2, ensure_ascii=False)
        feedback_text = f"\n\n上次计算结果验证失败，错误信息：\n{feedback_payload}\n\n请根据错误类型调整求解策略。这是第 {retry_count + 1} 次尝试。"
    
    # 构建提示
    prompt = PLAN_PROMPT.format(
        parsed_problem=json.dumps(parsed_problem, indent=2, ensure_ascii=False),
        error_feedback=feedback_text,
        node_count=node_count,
        member_count=member_count,
        total_dof=total_dof
    )
    
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=prompt)
    ]
    
    # 调用LLM
    response = llm.invoke(messages)
    content = response.content
    try:
        solution_plan = extract_json_object(content)
    except Exception as exc:
        solution_plan = _default_solution_plan(
            node_count=node_count,
            member_count=member_count,
            total_dof=total_dof,
            structure_type=structure_type,
            parse_error=str(exc),
        )

    solution_plan = _ensure_plan_defaults(solution_plan, node_count, member_count, total_dof, structure_type)
    
    display_plan(solution_plan)
    
    return {
        **state,
        "solution_plan": solution_plan,
        "current_step": "plan_solution"
    }


def _default_solution_plan(
    node_count: int,
    member_count: int,
    total_dof: int,
    structure_type: str = "plane_truss",
    parse_error: str = "",
) -> Dict[str, Any]:
    is_frame = structure_type == "plane_frame"
    is_mixed = structure_type == "space_beam_plate"
    dof_per_node = 6 if is_mixed else 3 if is_frame else 2
    dof_labels = ["ux", "uy", "uz", "rx", "ry", "rz"] if is_mixed else ["ux", "uy", "theta"] if is_frame else ["ux", "uy"]
    force_outputs = ["element_end_forces", "plate_resultants"] if is_mixed else ["element_end_forces"] if is_frame else ["member_forces"]
    return {
        "structure_type": structure_type,
        "method": "direct_stiffness_method",
        "node_count": node_count,
        "member_count": member_count,
        "dof_per_node": dof_per_node,
        "dof_labels": dof_labels,
        "total_dof": total_dof,
        "dof_map_rule": "node i -> 6*(i-1)+[0..5]" if is_mixed else "node i -> [3*(i-1), 3*(i-1)+1, 3*(i-1)+2]" if is_frame else "node i -> [2*(i-1), 2*(i-1)+1]",
        "required_steps": [
            "build_global_dof_mapping",
            "compute_element_length_and_direction_cosines",
            "dispatch_space_beam_12x12_and_plate4_24x24" if is_mixed else "compute_frame_element_stiffness" if is_frame else "compute_global_element_stiffness",
            "assemble_global_stiffness",
            "assemble_load_vector",
            "apply_boundary_conditions",
            "solve_displacements",
            "recover_beam_end_forces_and_plate_resultants" if is_mixed else "recover_frame_end_forces" if is_frame else "recover_member_forces",
            "recover_support_reactions",
            "emit_structured_result_json",
        ],
        "expected_outputs": ["node_displacements", *force_outputs, "support_reactions", "stiffness_checks"],
        "validation_items": [
            "syntax_check",
            "structured_json_output_check",
            "finite_number_check",
            "stiffness_symmetry_check",
            "reduced_stiffness_solvability_check",
            "node_equilibrium_check",
            "overall_equilibrium_check",
            "six_component_equilibrium_check" if is_mixed else "planar_equilibrium_check",
            "energy_consistency_check" if is_mixed else "planar_energy_check",
        ],
        "warnings": [f"LLM规划JSON解析失败，使用默认规划: {parse_error}"] if parse_error else [],
    }


def _ensure_plan_defaults(
    plan: Dict[str, Any],
    node_count: int,
    member_count: int,
    total_dof: int,
    structure_type: str,
) -> Dict[str, Any]:
    structure_type = structure_type if structure_type in {"plane_truss", "plane_frame", "space_beam_plate"} else "plane_truss"
    if not isinstance(plan, dict):
        return _default_solution_plan(node_count, member_count, total_dof, structure_type)

    defaults = _default_solution_plan(node_count, member_count, total_dof, structure_type)
    merged = {**defaults, **plan}
    merged["structure_type"] = structure_type
    merged["method"] = "direct_stiffness_method"
    merged["dof_per_node"] = defaults["dof_per_node"]
    merged["dof_labels"] = defaults["dof_labels"]
    merged["total_dof"] = total_dof
    return merged
