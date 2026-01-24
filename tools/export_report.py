"""
报告导出工具：将 Markdown 报告转换为 PDF 或 HTML
可独立运行，也可被其他模块调用
"""
import os
import sys
import subprocess
from pathlib import Path


def find_pandoc():
    """查找 Pandoc 可执行文件"""
    # 优先使用项目内置的 Pandoc
    script_dir = Path(__file__).parent.parent
    pandoc_paths = [
        script_dir / "pandoc" / "pandoc-3.1.11" / "pandoc.exe",
        "pandoc"  # 系统路径
    ]
    
    for path in pandoc_paths:
        try:
            if path == "pandoc":
                test_cmd = ["pandoc", "--version"]
            else:
                if not path.exists():
                    continue
                test_cmd = [str(path), "--version"]
            
            result = subprocess.run(
                test_cmd, 
                capture_output=True, 
                check=True, 
                timeout=5
            )
            print(f"✓ 找到 Pandoc: {path}")
            return str(path) if path != "pandoc" else "pandoc"
        except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
            continue
    
    return None


def find_xelatex():
    """查找 XeLaTeX 可执行文件"""
    xelatex_paths = [
        r"F:\MiKTex\miktex\bin\x64\xelatex.exe",
        r"C:\Program Files\MiKTeX\miktex\bin\x64\xelatex.exe",
        r"C:\Program Files\MiKTeX 2.9\miktex\bin\x64\xelatex.exe",
        "xelatex"  # 系统PATH
    ]
    
    for path in xelatex_paths:
        if path == "xelatex":
            return "xelatex"
        if os.path.exists(path):
            print(f"✓ 找到 XeLaTeX: {path}")
            return path
    
    return None


def export_to_pdf(md_path: str, output_dir: str = None, output_filename: str = None) -> bool:
    """
    将 Markdown 文件转换为 PDF
    
    Args:
        md_path: Markdown 文件路径
        output_dir: 输出目录（可选，默认为 MD 文件所在目录）
        output_filename: 输出PDF文件名（可选，默认为report.pdf）
    
    Returns:
        是否成功生成 PDF
    """
    md_path = Path(md_path)
    if not md_path.exists():
        print(f"❌ 错误：文件不存在: {md_path}")
        return False
    
    if output_dir is None:
        output_dir = md_path.parent
    else:
        output_dir = Path(output_dir)
    
    # 如果未指定输出文件名，使用默认名称或原文件名
    if output_filename is None:
        output_filename = "report.pdf"
    
    pdf_path = output_dir / output_filename
    
    print(f"\n{'='*60}")
    print("📄 导出 PDF 报告")
    print(f"{'='*60}")
    print(f"输入: {md_path}")
    print(f"输出: {pdf_path}")
    
    # 查找 Pandoc
    pandoc_cmd = find_pandoc()
    if not pandoc_cmd:
        print("\n❌ 错误：未找到 Pandoc")
        print("   请下载便携版到 f:\\agent\\pandoc 目录")
        print("   或从 https://pandoc.org/installing.html 安装")
        return False
    
    # 查找 XeLaTeX
    xelatex_path = find_xelatex()
    if not xelatex_path:
        print("\n⚠️  警告：未找到 XeLaTeX（需要 MiKTeX）")
        print("   将尝试使用系统默认的 LaTeX 引擎")
        xelatex_path = "xelatex"
    
    # 构建 Pandoc 命令
    cmd = [
        pandoc_cmd,
        str(md_path.absolute()),  # 使用绝对路径
        "-o", str(pdf_path.absolute()),  # 使用绝对路径
        f"--pdf-engine={xelatex_path}",
        "-V", "CJKmainfont=Microsoft YaHei",
        "--mathml",
        # 添加资源路径，让Pandoc能找到图片
        f"--resource-path={str(output_dir.absolute())}",
        # 减小页边距（上下左右各2cm）
        "-V", "geometry:margin=2cm"
    ]
    
    print(f"\n执行命令: {' '.join(cmd)}\n")
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=60
            # 不设置 cwd，让 Pandoc 在当前目录执行，但使用绝对路径
        )
        
        # 输出详细信息
        if result.stdout:
            print("标准输出:")
            print(result.stdout)
        
        if result.stderr:
            print("标准错误:")
            print(result.stderr)
        
        # 检查是否成功
        if result.returncode != 0:
            print(f"\n❌ PDF 生成失败，返回码: {result.returncode}")
            
            # 如果是 LaTeX 问题，尝试生成 HTML
            if "xelatex" in result.stderr.lower() or "latex" in result.stderr.lower():
                print("\n⚠️  LaTeX 引擎不可用，尝试生成 HTML...")
                return export_to_html(str(md_path), str(output_dir))
            
            return False
        
        if pdf_path.exists():
            print(f"\n✅ PDF 已生成: {pdf_path}")
            return True
        else:
            print(f"\n❌ PDF 文件未生成: {pdf_path}")
            return False
            
    except subprocess.TimeoutExpired:
        print("\n❌ PDF 生成超时（60秒）")
        return False
    except Exception as e:
        print(f"\n❌ PDF 生成异常: {e}")
        import traceback
        traceback.print_exc()
        return False


def export_to_html(md_path: str, output_dir: str = None) -> bool:
    """
    将 Markdown 文件转换为 HTML（备用方案）
    
    Args:
        md_path: Markdown 文件路径
        output_dir: 输出目录（可选，默认为 MD 文件所在目录）
    
    Returns:
        是否成功生成 HTML
    """
    md_path = Path(md_path)
    if not md_path.exists():
        print(f"❌ 错误：文件不存在: {md_path}")
        return False
    
    if output_dir is None:
        output_dir = md_path.parent
    else:
        output_dir = Path(output_dir)
    
    html_path = output_dir / "report.html"
    
    print(f"\n{'='*60}")
    print("🌐 导出 HTML 报告")
    print(f"{'='*60}")
    print(f"输入: {md_path}")
    print(f"输出: {html_path}")
    
    # 查找 Pandoc
    pandoc_cmd = find_pandoc()
    if not pandoc_cmd:
        print("\n❌ 错误：未找到 Pandoc")
        return False
    
    # 构建 Pandoc 命令
    cmd = [
        pandoc_cmd,
        str(md_path.absolute()),  # 使用绝对路径
        "-o", str(html_path.absolute()),  # 使用绝对路径
        "--standalone",
        "--mathjax",
        "-c", "https://cdn.jsdelivr.net/npm/github-markdown-css@5.1.0/github-markdown.min.css"
    ]
    
    print(f"\n执行命令: {' '.join(cmd)}\n")
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30
        )
        
        # 输出详细信息
        if result.stdout:
            print("标准输出:")
            print(result.stdout)
        
        if result.stderr:
            print("标准错误:")
            print(result.stderr)
        
        if result.returncode != 0:
            print(f"\n❌ HTML 生成失败，返回码: {result.returncode}")
            return False
        
        if html_path.exists():
            print(f"\n✅ HTML 已生成: {html_path}")
            print("   用浏览器打开可查看完整公式渲染")
            return True
        else:
            print(f"\n❌ HTML 文件未生成: {html_path}")
            return False
            
    except subprocess.TimeoutExpired:
        print("\n❌ HTML 生成超时（30秒）")
        return False
    except Exception as e:
        print(f"\n❌ HTML 生成异常: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """命令行入口"""
    if len(sys.argv) < 2:
        print("用法: python export_report.py <markdown_file> [output_dir]")
        print("示例: python export_report.py outputs/analysis_xxx/report.md")
        sys.exit(1)
    
    md_path = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else None
    
    # 先尝试 PDF
    print("="*60)
    print("尝试生成 PDF 报告...")
    print("="*60)
    success = export_to_pdf(md_path, output_dir)
    
    # 如果PDF失败，强制生成HTML
    if not success:
        print("\n" + "="*60)
        print("PDF 生成失败，生成 HTML 作为替代...")
        print("="*60)
        success = export_to_html(md_path, output_dir)
    
    # 确保至少有一个文件生成
    if not success:
        print("\n❌ 错误：PDF和HTML都生成失败")
        sys.exit(1)
    else:
        print("\n" + "="*60)
        print("✅ 报告导出完成")
        print("="*60)
        sys.exit(0)


if __name__ == "__main__":
    main()
