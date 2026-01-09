"""
代码执行节点：在Jupyter Kernel中执行生成的代码
"""
from typing import Dict, Any
from tools.code_executor import CodeExecutor


def execute_code_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    执行生成的代码
    
    Args:
        state: 当前状态
        
    Returns:
        更新后的状态
    """
    code = state.get("generated_code", "")
    
    print(f"\n{'='*60}")
    print("⚙️ 执行代码")
    print(f"{'='*60}")
    
    # 创建执行器
    executor = CodeExecutor()
    
    try:
        # 执行代码
        result = executor.execute(code)
        
        print("执行成功！")
        if result.get("stdout"):
            print("\n标准输出：")
            print(result["stdout"])
        
        if result.get("stderr"):
            print("\n警告/错误：")
            print(result["stderr"])
        
        print(f"{'='*60}\n")
        
        return {
            **state,
            "execution_result": result,
            "current_step": "execute_code"
        }
        
    except Exception as e:
        print(f"执行失败: {e}")
        print(f"{'='*60}\n")
        
        return {
            **state,
            "execution_result": {
                "success": False,
                "error": str(e),
                "stdout": "",
                "stderr": str(e)
            },
            "current_step": "execute_code"
        }
    finally:
        executor.cleanup()
