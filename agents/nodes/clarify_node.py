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
    message = state.get("clarification_message", "")
    questions = state.get("clarification_questions", [])
    
    print("\n" + "="*60)
    print("需要澄清以下问题：")
    print("="*60)
    if message:
        print(message)
        print("-"*60)
    for i, question in enumerate(questions, 1):
        print(f"{i}. {question}")
    print("="*60)
    print("\n请直接补充上述信息。程序会将补充内容与前文合并后继续解析。\n")
    
    return {
        **state,
        "current_step": "handle_clarification"
    }
