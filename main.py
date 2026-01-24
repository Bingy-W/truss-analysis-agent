"""
桁架结构分析AI智能体 - 主程序
"""
import os
import sys
from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic
from agents.workflow import create_truss_analysis_workflow
from custom_anthropic import ProxyAnthropic


def print_banner():
    """打印欢迎横幅"""
    banner = """
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║        桁架结构分析 AI 智能体                                 ║
║        Truss Analysis AI Agent                               ║
║                                                              ║
║        基于 Claude 3.5 Sonnet + LangGraph                    ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
"""
    print(banner)


def load_config():
    """加载配置"""
    load_dotenv()
    
    api_key = os.getenv("ANTHROPIC_API_KEY")
    api_base_url = os.getenv("ANTHROPIC_API_BASE_URL")
    api_key_header = os.getenv("ANTHROPIC_API_KEY_HEADER", "x-api-key")
    api_timeout = int(os.getenv("API_TIMEOUT", 180))
    if not api_key or api_key == "your_api_key_here":
        print("❌ 错误：未找到有效的 ANTHROPIC_API_KEY")
        print("\n请按以下步骤配置：")
        print("1. 复制 .env.example 为 .env")
        print("2. 编辑 .env 文件，填入你的 Anthropic API 密钥")
        print("3. 重新运行程序\n")
        sys.exit(1)
    
    model_name = os.getenv("MODEL_NAME", "claude-3-5-sonnet-20241022")
    timeout = int(os.getenv("CODE_EXECUTION_TIMEOUT", 30))
    max_retries = int(os.getenv("MAX_RETRY_COUNT", 2))
    
    return {
        "api_key": api_key,
        "model_name": model_name,
        "timeout": timeout,
        "max_retries": max_retries,
        "api_base_url": api_base_url,
        "api_key_header": api_key_header,
        "api_timeout": api_timeout,
    }


def get_multiline_input():
    """支持多行输入，输入空行结束"""
    print("🤔 请描述您的桁架结构（输入空行结束）：")
    lines = []
    while True:
        try:
            line = input("> ")
            if not line.strip():  # 空行结束输入
                break
            lines.append(line)
        except EOFError:
            break
    return "\n".join(lines)


def initialize_agent(config):
    """初始化智能体"""
    print("🔧 初始化智能体...")
    
    # 创建LLM（支持官方或代理端点）
    if config.get("api_base_url"):
        llm = ProxyAnthropic(
            model=config["model_name"],
            api_key=config["api_key"],
            base_url=config["api_base_url"],
            key_header=config.get("api_key_header", "x-api-key"),
            timeout=config.get("api_timeout", 180),
        )
        print(f"ℹ️  使用代理API: {config['api_base_url']}")
        print(f"ℹ️  超时设置: {config.get('api_timeout', 180)}秒")
    else:
        llm = ChatAnthropic(
            model=config["model_name"],
            anthropic_api_key=config["api_key"],
            temperature=0.3,
            max_tokens=4096
        )
    
    # 创建工作流
    workflow = create_truss_analysis_workflow(llm)
    
    print("✓ 智能体初始化完成\n")
    
    return workflow


def run_analysis(workflow, user_input: str):
    """运行分析"""
    print(f"\n{'='*60}")
    print("🚀 开始分析")
    print(f"{'='*60}\n")
    
    # 初始化状态
    initial_state = {
        "user_input": user_input,
        "messages": [],
        "parsed_problem": None,
        "clarification_needed": False,
        "clarification_questions": [],
        "solution_plan": None,
        "derivation": None,
        "generated_code": None,
        "execution_result": None,
        "verification": None,
        "report": None,
        "report_path": None,
        "retry_count": 0,
        "error_feedback": None,
        "current_step": "start"
    }
    
    try:
        # 执行工作流
        result = workflow.invoke(initial_state)
        
        # 检查是否需要澄清
        if result.get("clarification_needed", False):
            print("\n💡 提示：请根据上述问题完善您的描述，然后重新运行程序。\n")
            return None
        
        # 分析完成
        report_path = result.get("report_path")
        pdf_path = result.get("pdf_path")
        if report_path:
            print(f"\n{'='*60}")
            print("✅ 分析完成！")
            print(f"{'='*60}")
            print(f"\n📄 Markdown 报告: {report_path}")
            if pdf_path:
                if pdf_path.endswith('.html'):
                    print(f"🌐 HTML 报告（含公式渲染）: {pdf_path}")
                else:
                    print(f"📑 PDF 报告: {pdf_path}")
            
            # 显示报告预览
            report_content = result.get("report", "")
            if report_content:
                preview = report_content[:500]
                print(f"\n报告预览：\n{preview}...")
            
            print(f"\n{'='*60}\n")
        
        return result
        
    except Exception as e:
        print(f"\n❌ 分析过程中发生错误: {e}")
        import traceback
        traceback.print_exc()
        return None


def main():
    """主函数"""
    print_banner()
    
    # 加载配置
    try:
        config = load_config()
    except Exception as e:
        print(f"配置加载失败: {e}")
        return
    
    # 初始化智能体
    try:
        workflow = initialize_agent(config)
    except Exception as e:
        print(f"智能体初始化失败: {e}")
        import traceback
        traceback.print_exc()
        return
    
    print("="*60)
    print("📝 使用说明")
    print("="*60)
    print("请用自然语言描述您要分析的桁架结构。")
    print("包括：节点位置、杆件连接、荷载、支座类型等信息。")
    print("\n【支持多行输入】输入完成后按回车输入空行结束")
    print("\n示例：")
    print("  分析桁架结构：")
    print("  - 节点1在(0,0)，固定支座")
    print("  - 节点2在(4,0)，滚动支座")
    print("  - 节点3在(2,3)")
    print("  - 杆件连接：1-2, 1-3, 2-3")
    print("  - 节点3受向下200N的力")
    print("  (然后按回车输入空行)")
    print("\n输入 'quit' 或 'exit' 退出程序")
    print("="*60 + "\n")
    
    # 交互循环
    while True:
        try:
            user_input = get_multiline_input().strip()
            
            if not user_input:
                print("输入不能为空，请重新输入。\n")
                continue
            
            if user_input.lower() in ['quit', 'exit', 'q']:
                print("\n👋 再见！\n")
                break
            
            # 运行分析
            result = run_analysis(workflow, user_input)
            
            # 询问是否继续
            print("\n" + "="*60)
            continue_input = input("\n是否继续分析其他桁架？(y/n): ").strip().lower()
            if continue_input not in ['y', 'yes', '是']:
                print("\n👋 感谢使用！\n")
                break
            
            print("\n")
            
        except KeyboardInterrupt:
            print("\n\n👋 程序被中断，再见！\n")
            break
        except Exception as e:
            print(f"\n发生错误: {e}")
            import traceback
            traceback.print_exc()
            
            continue_input = input("\n是否继续？(y/n): ").strip().lower()
            if continue_input not in ['y', 'yes', '是']:
                break


if __name__ == "__main__":
    main()
