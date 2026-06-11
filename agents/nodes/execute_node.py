"""
代码执行节点：在Jupyter Kernel中执行生成的代码
"""
import os
from typing import Dict, Any
from tools.code_executor import CodeExecutor
from tools.terminal_display import display_execution_result
from tools.validator import extract_structured_result


def execute_code_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    执行生成的代码
    
    Args:
        state: 当前状态
        
    Returns:
        更新后的状态
    """
    code = state.get("generated_code", "")
    code_validation = state.get("generated_code_validation") or {}
    
    if code_validation and not code_validation.get("passed", False):
        error_type = code_validation.get("error_type", "generated_code_invalid")
        feedback = code_validation.get("feedback", "生成代码静态检查失败")
        execution_result = {
            "success": False,
            "error_type": error_type,
            "error": feedback,
            "stdout": "",
            "stderr": feedback,
            "structured_result": None,
            "structured_result_error": None,
            "figures": [],
        }
        display_execution_result(execution_result)
        return {
            **state,
            "execution_result": execution_result,
            "current_step": "execute_code",
        }
    
    # 创建执行器
    executor = CodeExecutor()
    
    try:
        # 执行代码
        result = executor.execute(code)
        result["error_type"] = None if result.get("success", False) else _classify_execution_error(result)
        result["structured_result"] = None
        result["structured_result_error"] = None
        result["figures"] = _collect_generated_figures()

        if result.get("success", False):
            try:
                result["structured_result"] = extract_structured_result(result.get("stdout", ""))
            except ValueError as exc:
                result["structured_result_error"] = str(exc)
        
        display_execution_result(result)
        
        return {
            **state,
            "execution_result": result,
            "current_step": "execute_code"
        }
        
    except Exception as e:
        execution_result = {
            "success": False,
            "error_type": _classify_exception(e),
            "error": str(e),
            "stdout": "",
            "stderr": str(e),
            "structured_result": None,
            "structured_result_error": None,
            "figures": _collect_generated_figures(),
        }
        display_execution_result(execution_result)
        return {
            **state,
            "execution_result": execution_result,
            "current_step": "execute_code"
        }
    finally:
        executor.cleanup()


def _collect_generated_figures():
    figures = []
    if os.path.exists("force_diagram.png"):
        figures.append("force_diagram.png")
    return figures


def _classify_execution_error(result: Dict[str, Any]) -> str:
    text = f"{result.get('error', '')}\n{result.get('stderr', '')}".lower()
    if "timeout" in text:
        return "timeout"
    if "syntaxerror" in text:
        return "syntax_error"
    if "singular" in text or "linargerror" in text or "linalgerror" in text:
        return "singular_matrix"
    return "runtime_error"


def _classify_exception(exc: Exception) -> str:
    text = str(exc).lower()
    if "timeout" in text:
        return "timeout"
    if "syntax" in text:
        return "syntax_error"
    return "runtime_error"
