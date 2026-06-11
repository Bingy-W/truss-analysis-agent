"""
代码生成节点：生成Python代码实现杆系结构分析
"""
import json
from typing import Dict, Any
from langchain_core.messages import HumanMessage, SystemMessage
from prompts.system_prompts import SYSTEM_PROMPT, GENERATE_CODE_PROMPT
from tools.code_validator import validate_generated_code
from tools.terminal_display import debug_output_enabled, display_code_generation


def generate_code_node(state: Dict[str, Any], llm) -> Dict[str, Any]:
    """
    生成杆系结构分析代码
    
    Args:
        state: 当前状态
        llm: 语言模型
        
    Returns:
        更新后的状态
    """
    derivation = state.get("derivation", {})
    parsed_problem = state.get("parsed_problem", {})
    
    # 构建提示
    prompt = GENERATE_CODE_PROMPT.format(
        derivation=json.dumps(derivation, indent=2, ensure_ascii=False),
        parsed_problem=json.dumps(parsed_problem, indent=2, ensure_ascii=False)
    )
    
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=prompt)
    ]
    
    # 调用LLM
    response = llm.invoke(messages)
    raw_code = response.content
    code, code_validation = validate_generated_code(raw_code)
    
    display_code_generation(code_validation)
    if debug_output_enabled():
        print("调试：生成代码预览")
        print(code[:500] + "..." if len(code) > 500 else code)
    
    return {
        **state,
        "generated_code": code,
        "generated_code_validation": code_validation,
        "current_step": "generate_code"
    }
