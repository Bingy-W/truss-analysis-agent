"""
理论推导节点：生成详细的力学推导过程
"""
import json
from typing import Dict, Any
from langchain_core.messages import HumanMessage, SystemMessage
from prompts.system_prompts import SYSTEM_PROMPT, DERIVE_PROMPT


def derive_equations_node(state: Dict[str, Any], llm) -> Dict[str, Any]:
    """
    进行详细的理论推导
    
    Args:
        state: 当前状态
        llm: 语言模型
        
    Returns:
        更新后的状态
    """
    solution_plan = state.get("solution_plan", "")
    parsed_problem = state.get("parsed_problem", {})
    
    # 构建提示
    prompt = DERIVE_PROMPT.format(
        solution_plan=solution_plan,
        parsed_problem=json.dumps(parsed_problem, indent=2, ensure_ascii=False)
    )
    
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=prompt)
    ]
    
    # 调用LLM
    response = llm.invoke(messages)
    content = response.content
    
    # 尝试提取JSON格式的推导结果
    derivation_data = None
    try:
        if "```json" in content:
            json_start = content.find("```json") + 7
            json_end = content.find("```", json_start)
            json_str = content[json_start:json_end].strip()
            derivation_data = json.loads(json_str)
        elif "```" in content:
            json_start = content.find("```") + 3
            json_end = content.find("```", json_start)
            json_str = content[json_start:json_end].strip()
            derivation_data = json.loads(json_str)
    except json.JSONDecodeError:
        pass
    
    # 如果无法解析JSON，将整个内容作为推导过程
    if derivation_data is None:
        derivation_data = {
            "full_text": content,
            "support_reactions": {},
            "member_forces": [],
            "summary_latex": content
        }
    
    print(f"\n{'='*60}")
    print("🔬 理论推导")
    print(f"{'='*60}")
    print(content[:1000] + "..." if len(content) > 1000 else content)
    print(f"{'='*60}\n")
    
    return {
        **state,
        "derivation": derivation_data,
        "current_step": "derive_equations"
    }
