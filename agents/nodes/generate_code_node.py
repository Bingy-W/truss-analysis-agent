"""
代码生成节点：生成Python代码实现桁架分析
"""
import json
from typing import Dict, Any
from langchain_core.messages import HumanMessage, SystemMessage
from prompts.system_prompts import SYSTEM_PROMPT, GENERATE_CODE_PROMPT


def generate_code_node(state: Dict[str, Any], llm) -> Dict[str, Any]:
    """
    生成桁架分析代码
    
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
    code = response.content
    
    # 清理代码（移除可能的markdown标记）
    if "```python" in code:
        code_start = code.find("```python") + 9
        code_end = code.find("```", code_start)
        if code_end == -1:
            # 代码块未闭合，使用全部剩余内容
            code = code[code_start:].strip()
        else:
            code = code[code_start:code_end].strip()
    elif "```" in code:
        code_start = code.find("```") + 3
        code_end = code.find("```", code_start)
        if code_end == -1:
            code = code[code_start:].strip()
        else:
            code = code[code_start:code_end].strip()
    
    # 基本完整性检查：Python语法基础检查
    try:
        compile(code, '<generated>', 'exec')
    except SyntaxError as e:
        print(f"⚠️ 警告：生成的代码有语法错误: {e}")
        print(f"错误位置: 第{e.lineno}行")
        # 尝试截断到最后一个完整的函数/语句
        lines = code.split('\n')
        if e.lineno and e.lineno < len(lines):
            # 回退到错误行之前
            code = '\n'.join(lines[:e.lineno-1])
            print(f"已截断代码至第{e.lineno-1}行")
    
    print(f"\n{'='*60}")
    print("💻 生成的代码")
    print(f"{'='*60}")
    print(code[:500] + "..." if len(code) > 500 else code)
    print(f"{'='*60}\n")
    
    return {
        **state,
        "generated_code": code,
        "current_step": "generate_code"
    }
