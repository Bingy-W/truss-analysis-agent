"""
杆系结构分析AI智能体 - 主程序
"""
import os
import sys
from dotenv import load_dotenv
from agents.workflow import create_structural_analysis_workflow
from custom_kimi import KimiOpenAIChat
from tools.terminal_display import debug_output_enabled


def print_banner():
    """打印欢迎横幅"""
    banner = """
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║        杆系结构分析 AI 智能体                                 ║
║        Structural Analysis AI Agent                          ║
║                                                              ║
║        基于 Kimi K2.6 + LangGraph                            ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
"""
    print(banner)


def load_config():
    """加载配置"""
    load_dotenv()

    api_key = os.getenv("KIMI_API_KEY") or os.getenv("MOONSHOT_API_KEY")
    api_base_url = os.getenv("KIMI_API_BASE_URL", "https://api.moonshot.ai/v1")
    api_timeout = int(os.getenv("API_TIMEOUT", 180))
    if not api_key or api_key in {"your_kimi_api_key_here", "your_moonshot_api_key_here", "your_api_key_here"}:
        print("❌ 错误：未找到有效的 KIMI_API_KEY")
        print("\n请按以下步骤配置：")
        print("1. 复制 .env.example 为 .env")
        print("2. 编辑 .env 文件，填入你的 Kimi/Moonshot API 密钥")
        print("3. 重新运行程序\n")
        sys.exit(1)

    model_name = os.getenv("KIMI_MODEL_NAME", "kimi-k2.6")
    max_tokens = int(os.getenv("KIMI_MAX_TOKENS", 8192))
    api_retries = int(os.getenv("KIMI_API_RETRY_COUNT", 3))
    thinking = os.getenv("KIMI_THINKING", "disabled")
    temperature_raw = os.getenv("KIMI_TEMPERATURE", "").strip()
    temperature = float(temperature_raw) if temperature_raw else None
    timeout = int(os.getenv("CODE_EXECUTION_TIMEOUT", 30))
    max_retries = int(os.getenv("MAX_RETRY_COUNT", 2))

    return {
        "api_key": api_key,
        "model_name": model_name,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "thinking": thinking,
        "timeout": timeout,
        "max_retries": max_retries,
        "api_retries": api_retries,
        "api_base_url": api_base_url,
        "api_timeout": api_timeout,
    }


def get_multiline_input():
    """支持多行输入，输入空行结束"""
    print("请描述您的桁架、刚架或空间梁-平板壳结构（输入空行结束）：")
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

    llm = KimiOpenAIChat(
        api_key=config["api_key"],
        model=config["model_name"],
        base_url=config["api_base_url"],
        timeout=config.get("api_timeout", 180),
        max_tokens=config.get("max_tokens", 8192),
        temperature=config.get("temperature"),
        thinking=config.get("thinking", "disabled"),
        max_retries=config.get("api_retries", 3),
    )
    print(f"ℹ️  使用 Kimi API: {config['api_base_url']}")
    print(f"ℹ️  模型: {config['model_name']}")
    print(f"ℹ️  最大输出Token: {config.get('max_tokens', 8192)}")
    print(f"ℹ️  超时设置: {config.get('api_timeout', 180)}秒")
    
    # 创建工作流
    workflow = create_structural_analysis_workflow(llm, max_retries=config.get("max_retries", 2))
    
    print("✓ 智能体初始化完成\n")
    
    return workflow


def run_analysis(workflow, user_input: str):
    """运行分析"""
    print(f"\n{'='*60}")
    print("🚀 开始分析")
    print(f"{'='*60}\n")
    
    current_input = user_input
    
    try:
        while True:
            # 执行工作流
            result = workflow.invoke(_initial_state(current_input))

            # 连续澄清：直接收集用户补充信息后重跑解析流程
            if result.get("clarification_needed", False):
                additions = _collect_clarification_answers(result.get("clarification_questions", []))
                if additions is None:
                    return None
                current_input = current_input + "\n\n补充信息：\n" + additions
                print("\n已收到补充信息，继续分析...\n")
                continue

            break
        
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
            
            print(f"\n{'='*60}\n")
        
        return result
        
    except Exception as e:
        print(f"\n❌ 分析过程中发生错误: {e}")
        if _looks_like_connection_error(e):
            print("网络连接或模型服务暂时不可用。请稍后重试，或检查 KIMI_API_BASE_URL、代理和网络连接。")
        if debug_output_enabled():
            import traceback
            traceback.print_exc()
        return None


def _initial_state(user_input: str):
    return {
        "user_input": user_input,
        "messages": [],
        "parsed_problem": None,
        "parsed_validation": None,
        "model_draft": None,
        "completeness_diagnostic": None,
        "clarification_needed": False,
        "clarification_message": "",
        "clarification_questions": [],
        "solution_plan": None,
        "derivation": None,
        "derivation_validation": None,
        "generated_code": None,
        "generated_code_validation": None,
        "execution_result": None,
        "verification": None,
        "report": None,
        "report_path": None,
        "retry_count": 0,
        "error_feedback": None,
        "current_step": "start",
    }


def _collect_clarification_answers(questions):
    if not questions:
        questions = ["请补充缺失的结构类型、材料、截面、荷载或支座信息。"]
    print("\n💡 需要补充信息。输入 quit/exit/q 可退出当前分析。\n")
    answers = []
    for index, question in enumerate(questions, 1):
        answer = input(f"{index}. {question}\n> ").strip()
        if answer.lower() in ["quit", "exit", "q"]:
            print("\n已退出当前分析。\n")
            return None
        if answer:
            answers.append(f"{question}\n{answer}")
    if not answers:
        print("\n未提供补充信息，已退出当前分析。\n")
        return None
    return "\n".join(answers)


def _looks_like_connection_error(exc: Exception) -> bool:
    text = f"{type(exc).__name__}: {exc}".lower()
    return any(token in text for token in ["connection", "timeout", "disconnected", "remoteprotocolerror"])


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
    print("请用自然语言描述您要分析的桁架或刚架结构。")
    print("包括：节点位置、杆件连接、荷载、支座类型等信息。")
    print("\n【支持多行输入】输入完成后按回车输入空行结束")
    print("\n示例：")
    print("  分析桁架结构：")
    print("  - 节点1在(0,0)，固定支座")
    print("  - 节点2在(4,0)，滚动支座")
    print("  - 节点3在(2,3)")
    print("  - 杆件连接：1-2, 1-3, 2-3")
    print("  - 节点3受向下200N的力")
    print("  - E=2.1e11 Pa，A=0.01 m^2")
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
