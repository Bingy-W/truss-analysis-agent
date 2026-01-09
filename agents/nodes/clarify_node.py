"""
澄清节点：处理需要用户澄清的问题
"""
from typing import Dict, Any


def handle_clarification_node(state: Dict[str, Any], llm) -> Dict[str, Any]:
    """
    处理需要澄清的问题
    
    Args:
        state: 当前状态
        llm: 语言模型
        
    Returns:
        更新后的状态（包含澄清问题）
    """
    questions = state.get("clarification_questions", [])
    
    print("\n" + "="*60)
    print("需要澄清以下问题：")
    print("="*60)
    for i, question in enumerate(questions, 1):
        print(f"{i}. {question}")
    print("="*60)
    print("\n请在主程序中回答这些问题，然后重新提交完整的描述。\n")
    
    return {
        **state,
        "current_step": "handle_clarification"
    }
