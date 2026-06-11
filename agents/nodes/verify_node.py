"""
验证节点：检查计算结果的正确性
"""
import json
from typing import Dict, Any
from langchain_core.messages import HumanMessage, SystemMessage
from prompts.system_prompts import SYSTEM_PROMPT, VERIFY_PROMPT
from tools.terminal_display import display_verification
from tools.validator import validate_results


def verify_results_node(state: Dict[str, Any], llm) -> Dict[str, Any]:
    """
    验证计算结果
    
    Args:
        state: 当前状态
        llm: 语言模型
        
    Returns:
        更新后的状态
    """
    execution_result = state.get("execution_result", {})
    parsed_problem = state.get("parsed_problem", {})
    derivation = state.get("derivation", {})
    retry_count = state.get("retry_count", 0)
    
    # 检查执行是否成功
    if not execution_result.get("success", True):
        error_type = execution_result.get("error_type", "runtime_error")
        verification_data = {
            "passed": False,
            "error_type": error_type,
            "feedback": f"代码执行失败: {execution_result.get('error', 'Unknown error')}",
            "checks": {"execution_success": False},
        }
        display_verification(verification_data)
        return {
            **state,
            "verification": verification_data,
            "error_feedback": {
                "error_type": error_type,
                "feedback": f"代码执行失败: {execution_result.get('error', 'Unknown error')}",
                "checks": {"execution_success": False},
            },
            "retry_count": retry_count + 1,
            "current_step": "verify_results"
        }
    
    # 使用工具进行基本验证
    basic_validation = validate_results(parsed_problem, execution_result)
    
    # 如果基本验证通过，使用LLM进行更详细的验证
    if basic_validation.get("passed", False):
        display_verification(basic_validation)
        return {
            **state,
            "verification": basic_validation,
            "current_step": "verify_results"
        }
    
    # 基本验证失败，使用LLM生成详细反馈
    print("验证未通过，正在生成修正反馈...")
    
    prompt = VERIFY_PROMPT.format(
        execution_result=json.dumps(execution_result, indent=2, ensure_ascii=False),
        parsed_problem=json.dumps(parsed_problem, indent=2, ensure_ascii=False),
        derivation=json.dumps(derivation, indent=2, ensure_ascii=False)
    )
    
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=prompt)
    ]
    
    # 调用LLM
    response = llm.invoke(messages)
    content = response.content
    
    # 尝试解析验证结果
    verification_data = basic_validation
    try:
        if "```json" in content:
            json_start = content.find("```json") + 7
            json_end = content.find("```", json_start)
            json_str = content[json_start:json_end].strip()
            verification_data = json.loads(json_str)
    except json.JSONDecodeError:
        verification_data["feedback"] = content

    verification_data.setdefault("error_type", basic_validation.get("error_type", "validation_error"))
    verification_data.setdefault("checks", basic_validation.get("checks", {}))
    verification_data.setdefault("errors", basic_validation.get("errors", []))
    verification_data.setdefault("max_node_error", basic_validation.get("max_node_error"))
    verification_data.setdefault("max_overall_error", basic_validation.get("max_overall_error"))
    
    display_verification(verification_data)
    
    return {
        **state,
        "verification": verification_data,
        "error_feedback": {
            "error_type": verification_data.get("error_type", "validation_error"),
            "feedback": verification_data.get("feedback", "验证失败"),
            "checks": verification_data.get("checks", {}),
            "errors": verification_data.get("errors", [])[:5],
        },
        "retry_count": retry_count + 1,
        "current_step": "verify_results"
    }
