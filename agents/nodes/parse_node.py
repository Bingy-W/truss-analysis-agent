"""
问题解析节点：从自然语言提取结构化桁架数据
"""
import json
from typing import Dict, Any
from langchain_core.messages import HumanMessage, SystemMessage
from prompts.system_prompts import SYSTEM_PROMPT, PARSE_PROMPT, CLARIFY_PROMPT
from tools.input_validator import validate_parsed_problem
from tools.json_utils import extract_json_object
from tools.model_completeness import diagnose_model_draft, fallback_clarification_questions
from tools.model_draft import normalize_model_draft
from tools.model_expander import expand_model_draft
from tools.terminal_display import debug_output_enabled, display_parsed_problem


def parse_problem_node(state: Dict[str, Any], llm) -> Dict[str, Any]:
    """
    解析用户输入的桁架描述
    
    Args:
        state: 当前状态
        llm: 语言模型
        
    Returns:
        更新后的状态
    """
    user_input = state.get("user_input", "")
    
    # 构建提示
    prompt = PARSE_PROMPT.format(user_input=user_input)
    
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=prompt)
    ]
    
    # 调用LLM
    response = llm.invoke(messages)
    content = response.content
    
    # 提取结构草稿，并由程序确定性展开为下游 parsed_problem
    try:
        extracted_data = extract_json_object(content)
        model_draft = normalize_model_draft(extracted_data)
        expanded_problem, expansion_errors = expand_model_draft(model_draft)
        expansion_errors.extend(_input_based_ambiguity_errors(user_input, model_draft))
        normalized_data: Dict[str, Any] = expanded_problem
        input_validation: Dict[str, Any]

        if expansion_errors:
            input_validation = _validation_from_errors(expansion_errors)
        else:
            normalized_data, input_validation = validate_parsed_problem(expanded_problem)

        diagnostic = diagnose_model_draft(
            model_draft,
            errors=expansion_errors,
            validation=input_validation,
        )
        clarification_needed = (
            not input_validation.get("passed", False)
            or not diagnostic.get("can_build_final_json", False)
        )

        clarification_questions = []
        clarification_message = ""
        if clarification_needed:
            clarification_payload = _generate_clarification_payload(
                llm=llm,
                user_input=user_input,
                model_draft=model_draft,
                diagnostic=diagnostic,
            )
            clarification_message = clarification_payload.get("clarification_message", "")
            clarification_questions = clarification_payload.get("clarification_questions", [])
        else:
            display_parsed_problem(normalized_data, input_validation)
        
        return {
            **state,
            "parsed_problem": normalized_data,
            "parsed_validation": input_validation,
            "model_draft": model_draft,
            "completeness_diagnostic": diagnostic,
            "clarification_needed": clarification_needed,
            "clarification_questions": clarification_questions,
            "clarification_message": clarification_message,
            "current_step": "parse_problem"
        }
        
    except Exception as e:
        print(f"输入解析失败：{e}")
        if debug_output_enabled():
            print(f"LLM原始响应: {content}")
        
        # 如果解析失败，标记需要澄清
        return {
            **state,
            "clarification_needed": True,
            "clarification_questions": [
                "抱歉，我无法完全理解您的描述。请更详细地说明桁架的几何形状、节点位置、杆件连接和荷载情况。"
            ],
            "current_step": "parse_problem"
        }


def _validation_from_errors(errors):
    return {
        "passed": False,
        "error_type": "incomplete_model_draft",
        "errors": list(errors),
        "warnings": [],
        "clarification_questions": [f"请补充或修正：{error}" for error in errors],
        "checks": {
            "structure_type_valid": not any("结构类型" in error for error in errors),
            "nodes_present": not any("坐标" in error or "节点" in error for error in errors),
            "members_present": not any("杆件" in error or "构件" in error or "拓扑" in error for error in errors),
            "loads_valid": not any("荷载" in error for error in errors),
            "supports_valid": not any("支座" in error or "约束" in error for error in errors),
            "material_valid": not any("弹性模量" in error or "材料" in error for error in errors),
            "section_valid": not any("截面" in error or "面积" in error or "惯性矩" in error for error in errors),
        },
    }


def _input_based_ambiguity_errors(user_input: str, model_draft: Dict[str, Any]):
    """Detect cases where the draft may have filled FEM-critical defaults."""
    errors = []
    text = str(user_input).lower()

    if model_draft.get("structure_type") == "plane_frame":
        has_explicit_frame_dofs = any(token in text for token in ["theta", "转角", "转动", "转动自由度", "ux", "uy", "三个自由度"])
        supports = (model_draft.get("support_spec") or {}).get("supports") or []
        has_fixed_support = any("fixed" in str(item.get("type", "")).lower() or "固" in str(item.get("type", "")) for item in supports if isinstance(item, dict))
        if has_fixed_support and not has_explicit_frame_dofs:
            errors.append("二维刚架柱脚固定需要明确是否同时约束水平位移、竖向位移和转角")

    if model_draft.get("structure_type") == "plane_truss":
        has_vague_diagonal = "斜腹杆" in user_input and "设置斜腹杆" in user_input
        has_diagonal_rule = any(token in user_input for token in ["col", "偶数", "奇偶", "交替", "方向", "单斜", "X形", "第0", "第 0"])
        if has_vague_diagonal and not has_diagonal_rule:
            errors.append("斜腹杆布置规则不明确，需要说明布置范围和方向")

    if model_draft.get("structure_type") == "plane_frame":
        has_multiple_sections = user_input.count("A=") >= 2 and user_input.count("I=") >= 2
        has_section_assignment = any(token in user_input for token in ["采用", "用于", "分配", "1-4 层柱", "1-4层柱", "5-8 层柱", "5-8层柱", "所有梁", "梁采用", "柱采用"])
        if has_multiple_sections and not has_section_assignment:
            errors.append("刚架给出多组截面参数时，需要明确各组用于哪些柱或梁")
    return errors


def _generate_clarification_payload(llm, user_input: str, model_draft: Dict[str, Any], diagnostic: Dict[str, Any]):
    prompt = CLARIFY_PROMPT.format(
        user_input=user_input,
        model_draft=json.dumps(model_draft, ensure_ascii=False, indent=2),
        diagnostic=json.dumps(diagnostic, ensure_ascii=False, indent=2),
    )
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=prompt),
    ]
    try:
        response = llm.invoke(messages)
        payload = extract_json_object(response.content)
        questions = payload.get("clarification_questions", [])
        if not isinstance(questions, list) or not questions:
            questions = fallback_clarification_questions(diagnostic)
        return {
            "clarification_message": str(payload.get("clarification_message", "")).strip(),
            "clarification_questions": [str(question) for question in questions if str(question).strip()],
        }
    except Exception:
        return {
            "clarification_message": "当前输入还不足以唯一生成有限元计算模型，请补充以下信息。",
            "clarification_questions": fallback_clarification_questions(diagnostic),
        }
