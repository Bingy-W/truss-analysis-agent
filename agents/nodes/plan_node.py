"""
求解方案规划节点
"""
import json
from typing import Dict, Any
from langchain_core.messages import HumanMessage, SystemMessage
from prompts.system_prompts import SYSTEM_PROMPT, PLAN_PROMPT


def plan_solution_node(state: Dict[str, Any], llm) -> Dict[str, Any]:
    """
    制定桁架分析求解方案
    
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
    member_count = len(parsed_problem.get("members", []))
    
    # 构建错误反馈提示
    feedback_text = ""
    if error_feedback:
        feedback_text = f"\n\n⚠️ 上次计算结果验证失败，错误信息：\n{error_feedback}\n\n请重新分析问题，调整求解策略。这是第 {retry_count + 1} 次尝试。"
    
    # 构建提示
    prompt = PLAN_PROMPT.format(
        parsed_problem=json.dumps(parsed_problem, indent=2, ensure_ascii=False),
        error_feedback=feedback_text,
        node_count=node_count,
        member_count=member_count
    )
    
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=prompt)
    ]
    
    # 调用LLM
    response = llm.invoke(messages)
    solution_plan = response.content
    
    print(f"\n{'='*60}")
    print("📋 求解方案")
    print(f"{'='*60}")
    print(solution_plan)
    print(f"{'='*60}\n")
    
    return {
        **state,
        "solution_plan": solution_plan,
        "current_step": "plan_solution"
    }
