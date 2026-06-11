"""
报告生成节点：生成完整的分析报告
"""
import json
import os
import sys
import subprocess
import shutil
from datetime import datetime
from typing import Dict, Any, Optional
from pathlib import Path
from langchain_core.messages import HumanMessage, SystemMessage
from prompts.system_prompts import SYSTEM_PROMPT, REPORT_PROMPT
from tools.terminal_display import debug_output_enabled


def _load_report_template() -> str:
    """加载报告模板作为参考格式"""
    template_path = Path(__file__).parent.parent.parent / "templates" / "report_template.md"
    try:
        with open(template_path, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        # 如果模板文件不存在，返回空字符串（使用默认格式）
        return ""


def _create_fallback_html(md_path: str, output_dir: str) -> bool:
    """
    创建备用HTML（当Pandoc不可用时）
    使用简单的Markdown to HTML转换
    """
    try:
        html_path = os.path.join(output_dir, "report.html")
        
        # 读取Markdown内容
        with open(md_path, "r", encoding="utf-8") as f:
            md_content = f.read()
        
        # 简单的HTML模板（带MathJax支持）
        html_template = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>杆系结构分析报告</title>
    <script src="https://polyfill.io/v3/polyfill.min.js?features=es6"></script>
    <script id="MathJax-script" async src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js"></script>
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/github-markdown-css@5.1.0/github-markdown.min.css">
    <style>
        body {{
            font-family: "Microsoft YaHei", sans-serif;
            max-width: 900px;
            margin: 40px auto;
            padding: 20px;
            background: #f5f5f5;
        }}
        .markdown-body {{
            background: white;
            padding: 40px;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }}
        img {{
            max-width: 100%;
            height: auto;
        }}
    </style>
</head>
<body>
    <div class="markdown-body">
{content}
    </div>
</body>
</html>"""
        
        # 简单的Markdown转换（处理基本格式）
        html_content = md_content
        
        # 保存HTML
        final_html = html_template.format(content=html_content)
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(final_html)
        
        return os.path.exists(html_path)
        
    except Exception as e:
        print(f"备用HTML生成失败: {e}")
        return False


def generate_report_node(state: Dict[str, Any], llm) -> Dict[str, Any]:
    """
    生成最终分析报告
    
    Args:
        state: 当前状态
        llm: 语言模型
        
    Returns:
        更新后的状态
    """
    user_input = state.get("user_input", "")
    parsed_problem = state.get("parsed_problem", {})
    solution_plan = state.get("solution_plan", "")
    derivation = state.get("derivation", {})
    execution_result = state.get("execution_result", {})
    verification = state.get("verification", {})
    
    print(f"\n{'='*60}")
    print("📄 生成报告")
    print(f"{'='*60}")
    
    # 检查验证结果
    verification_warning = ""
    if not verification.get("passed", False):
        verification_warning = """
⚠️ **警告**：计算结果未通过验证检查，可能存在错误。请仔细检查结果的合理性。

验证反馈：
{}
""".format(verification.get("feedback", "未知错误"))
    
    # 加载报告模板作为格式参考
    template_content = _load_report_template()
    template_instruction = ""
    if template_content:
        template_instruction = f"""

## 报告格式参考

请按照以下模板格式生成报告（保持相同的章节结构和编号）：

```markdown
{template_content}
```

**重要**：用实际数据填充模板中的占位符（如[节点数]、[数值]、...等），保持相同的章节层次和表格格式。
"""
    
    # 构建提示
    prompt = REPORT_PROMPT.format(
        user_input=user_input,
        parsed_problem=json.dumps(parsed_problem, indent=2, ensure_ascii=False),
        solution_plan=json.dumps(solution_plan, indent=2, ensure_ascii=False),
        derivation=json.dumps(derivation, indent=2, ensure_ascii=False),
        execution_result=json.dumps(execution_result, indent=2, ensure_ascii=False),
        verification=json.dumps(verification, indent=2, ensure_ascii=False),
        verification_warning=verification_warning
    ) + template_instruction
    
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=prompt)
    ]
    
    # 调用LLM
    response = llm.invoke(messages)
    report_content = response.content
    
    # 清理markdown标记
    if "```markdown" in report_content:
        md_start = report_content.find("```markdown") + 11
        md_end = report_content.find("```", md_start)
        report_content = report_content[md_start:md_end].strip()
    elif report_content.startswith("```") and report_content.count("```") >= 2:
        md_start = report_content.find("```") + 3
        md_end = report_content.find("```", md_start)
        report_content = report_content[md_start:md_end].strip()
    
    # 创建输出目录
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = os.path.join("outputs", f"analysis_{timestamp}")
    images_dir = os.path.join(output_dir, "images")
    os.makedirs(images_dir, exist_ok=True)
    
    # 移动生成的图片到输出目录
    if os.path.exists("force_diagram.png"):
        shutil.move("force_diagram.png", os.path.join(images_dir, "force_diagram.png"))
        print(f"✓ 图片已移动至: {images_dir}")
    
    # 强制规范图片路径（无论LLM生成什么都统一替换）
    report_content = report_content.replace("](force_diagram.png)", "](images/force_diagram.png)")
    report_content = report_content.replace("](/force_diagram.png)", "](images/force_diagram.png)")
    report_content = report_content.replace("](./force_diagram.png)", "](images/force_diagram.png)")
    
    # 保存报告
    report_path = os.path.join(output_dir, "report.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_content)
    
    print(f"✓ Markdown报告已保存: {report_path}")
    
    # 强制调用导出脚本生成PDF
    pdf_path = None
    export_success = False
    
    try:
        # 获取导出脚本路径
        script_dir = Path(__file__).parent.parent.parent
        export_script = script_dir / "tools" / "export_report.py"
        
        if not export_script.exists():
            print(f"❌ 错误：导出脚本不存在: {export_script}")
            raise FileNotFoundError(f"导出脚本未找到: {export_script}")
        
        print(f"\n开始生成PDF...")
        
        # 调用导出脚本
        python_exe = sys.executable
        result = subprocess.run(
            [python_exe, str(export_script), report_path, output_dir],
            capture_output=True,
            text=True,
            timeout=90
        )
        
        # 导出脚本的详细输出只在调试模式显示，避免把命令和内部日志暴露给用户。
        if result.stdout and debug_output_enabled():
            print(result.stdout)
        if result.stderr and "WARNING" not in result.stderr and debug_output_enabled():
            print("错误信息:")
            print(result.stderr)
        
        # 检查生成的文件
        pdf_file = os.path.join(output_dir, "report.pdf")
        html_file = os.path.join(output_dir, "report.html")
        
        if os.path.exists(pdf_file):
            pdf_path = pdf_file
            export_success = True
            print(f"\n✅ PDF报告生成成功: {pdf_path}")
        elif os.path.exists(html_file):
            pdf_path = html_file
            export_success = True
            print(f"\n✅ HTML报告生成成功: {pdf_path}")
        else:
            print(f"\n⚠️ 警告：PDF和HTML都未生成")
            # 如果都没生成，尝试强制生成HTML
            print("尝试强制生成HTML备份...")
            _create_fallback_html(report_path, output_dir)
            html_file = os.path.join(output_dir, "report.html")
            if os.path.exists(html_file):
                pdf_path = html_file
                export_success = True
                print(f"✅ 备用HTML已生成: {pdf_path}")
            
    except subprocess.TimeoutExpired:
        print(f"\n❌ PDF导出超时，尝试生成HTML备份...")
        _create_fallback_html(report_path, output_dir)
        pdf_path = os.path.join(output_dir, "report.html")
        export_success = os.path.exists(pdf_path)
        
    except Exception as e:
        print(f"\n❌ PDF导出异常: {e}")
        if debug_output_enabled():
            import traceback
            traceback.print_exc()
        print("尝试生成HTML备份...")
        _create_fallback_html(report_path, output_dir)
        pdf_path = os.path.join(output_dir, "report.html")
        export_success = os.path.exists(pdf_path)
    
    if not export_success:
        print("\n⚠️ 所有导出方式均失败，仅保留Markdown报告")
    
    print(f"{'='*60}\n")
    
    return {
        **state,
        "report": report_content,
        "report_path": report_path,
        "pdf_path": pdf_path,
        "current_step": "generate_report"
    }
