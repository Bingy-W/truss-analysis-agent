"""
问题解析节点：从自然语言提取结构化桁架数据
"""
import json
from typing import Dict, Any
from langchain_core.messages import HumanMessage, SystemMessage
from prompts.system_prompts import SYSTEM_PROMPT, PARSE_PROMPT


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
    
    # 提取JSON
    try:
        # 尝试找到JSON代码块
        if "```json" in content:
            json_start = content.find("```json") + 7
            json_end = content.find("```", json_start)
            json_str = content[json_start:json_end].strip()
        elif "```" in content:
            json_start = content.find("```") + 3
            json_end = content.find("```", json_start)
            json_str = content[json_start:json_end].strip()
        else:
            # 尝试直接解析整个内容
            json_str = content.strip()
        
        parsed_data = json.loads(json_str)
        
        return {
            **state,
            "parsed_problem": parsed_data,
            "clarification_needed": parsed_data.get("clarification_needed", False),
            "clarification_questions": parsed_data.get("clarification_questions", []),
            "current_step": "parse_problem"
        }
        
    except json.JSONDecodeError as e:
        print(f"JSON解析错误: {e}")
        print(f"LLM响应: {content}")
        
        # 如果解析失败，标记需要澄清
        return {
            **state,
            "clarification_needed": True,
            "clarification_questions": [
                "抱歉，我无法完全理解您的描述。请更详细地说明桁架的几何形状、节点位置、杆件连接和荷载情况。"
            ],
            "current_step": "parse_problem"
        }
