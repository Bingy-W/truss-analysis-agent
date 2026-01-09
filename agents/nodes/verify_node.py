"""
验证节点：检查计算结果的正确性
"""
import json
from typing import Dict, Any
from langchain_core.messages import HumanMessage, SystemMessage
from prompts.system_prompts import SYSTEM_PROMPT, VERIFY_PROMPT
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
    
    print(f"\n{'='*60}")
    print("✅ 验证结果")
    print(f"{'='*60}")
    
    # 检查执行是否成功
    if not execution_result.get("success", True):
        print("代码执行失败，跳过验证")
        return {
            **state,
            "verification": {
                "passed": False,
                "feedback": f"代码执行失败: {execution_result.get('error', 'Unknown error')}"
            },
            "error_feedback": f"代码执行失败: {execution_result.get('error', 'Unknown error')}",
            "retry_count": retry_count + 1,
            "current_step": "verify_results"
        }
    
    # 使用工具进行基本验证
    basic_validation = validate_results(parsed_problem, execution_result)
    
    # 如果基本验证通过，使用LLM进行更详细的验证
    if basic_validation.get("passed", False):
        print("✓ 基本验证通过")
        print(f"{'='*60}\n")
        
        return {
            **state,
            "verification": basic_validation,
            "current_step": "verify_results"
        }
    
    # 基本验证失败，使用LLM生成详细反馈
    print("✗ 基本验证失败，生成详细反馈...")
    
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
    
    print(f"反馈: {verification_data.get('feedback', 'No feedback')}")
    print(f"{'='*60}\n")
    
    return {
        **state,
        "verification": verification_data,
        "error_feedback": verification_data.get("feedback", "验证失败"),
        "retry_count": retry_count + 1,
        "current_step": "verify_results"
    }
