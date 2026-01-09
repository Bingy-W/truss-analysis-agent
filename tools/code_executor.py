"""
代码执行器：在Jupyter Kernel中安全执行Python代码
"""
import os
import time
from typing import Dict, Any
from jupyter_client import KernelManager
import queue


class CodeExecutor:
    """代码执行器，使用Jupyter Kernel"""
    
    def __init__(self, timeout: int = 30):
        """
        初始化执行器
        
        Args:
            timeout: 执行超时时间（秒）
        """
        self.timeout = timeout
        self.kernel_manager = KernelManager()
        self.kernel_manager.start_kernel()
        self.kernel_client = self.kernel_manager.client()
        self.kernel_client.start_channels()
        
        # 等待kernel准备就绪
        self.kernel_client.wait_for_ready(timeout=10)
        
        # 预加载常用库
        self._preload_libraries()
    
    def _preload_libraries(self):
        """预加载numpy和matplotlib"""
        preload_code = """
import numpy as np
import matplotlib
matplotlib.use('Agg')  # 使用非交互式后端
import matplotlib.pyplot as plt

# 设置中文字体为微软雅黑
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

import warnings
warnings.filterwarnings('ignore')
print("Libraries preloaded successfully")
"""
        result = self._execute_code(preload_code, timeout=10)
        if result.get("success"):
            print("✓ NumPy和Matplotlib已预加载（中文字体：微软雅黑）")
    
    def _execute_code(self, code: str, timeout: int = None) -> Dict[str, Any]:
        """
        执行代码并获取结果
        
        Args:
            code: 要执行的Python代码
            timeout: 超时时间
            
        Returns:
            执行结果字典
        """
        if timeout is None:
            timeout = self.timeout
        
        # 执行代码
        msg_id = self.kernel_client.execute(code)
        
        stdout_lines = []
        stderr_lines = []
        execution_error = None
        
        start_time = time.time()
        
        while True:
            # 检查超时
            if time.time() - start_time > timeout:
                return {
                    "success": False,
                    "error": f"Execution timeout ({timeout}s)",
                    "stdout": "\n".join(stdout_lines),
                    "stderr": "Execution timeout"
                }
            
            try:
                msg = self.kernel_client.get_iopub_msg(timeout=1)
                
                msg_type = msg['msg_type']
                content = msg['content']
                
                # 收集输出
                if msg_type == 'stream':
                    if content['name'] == 'stdout':
                        stdout_lines.append(content['text'])
                    elif content['name'] == 'stderr':
                        stderr_lines.append(content['text'])
                
                # 收集错误
                elif msg_type == 'error':
                    execution_error = {
                        'ename': content['ename'],
                        'evalue': content['evalue'],
                        'traceback': '\n'.join(content['traceback'])
                    }
                
                # 执行完成
                elif msg_type == 'status' and content['execution_state'] == 'idle':
                    break
                    
            except queue.Empty:
                continue
            except Exception as e:
                return {
                    "success": False,
                    "error": str(e),
                    "stdout": "\n".join(stdout_lines),
                    "stderr": "\n".join(stderr_lines)
                }
        
        # 检查是否有执行错误
        if execution_error:
            return {
                "success": False,
                "error": f"{execution_error['ename']}: {execution_error['evalue']}",
                "stdout": "\n".join(stdout_lines),
                "stderr": execution_error['traceback']
            }
        
        return {
            "success": True,
            "stdout": "\n".join(stdout_lines),
            "stderr": "\n".join(stderr_lines)
        }
    
    def execute(self, code: str) -> Dict[str, Any]:
        """
        执行用户代码
        
        Args:
            code: 要执行的Python代码
            
        Returns:
            执行结果
        """
        return self._execute_code(code, timeout=self.timeout)
    
    def cleanup(self):
        """清理资源"""
        try:
            self.kernel_client.stop_channels()
            self.kernel_manager.shutdown_kernel()
        except Exception as e:
            print(f"清理Kernel时出错: {e}")
