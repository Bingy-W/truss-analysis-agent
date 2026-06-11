"""
快速设置脚本
运行此脚本进行初始化设置
"""
import os
import sys
import subprocess


def print_step(step_num, message):
    """打印步骤信息"""
    print(f"\n{'='*60}")
    print(f"步骤 {step_num}: {message}")
    print('='*60)


def check_python_version():
    """检查Python版本"""
    print_step(1, "检查Python版本")
    version = sys.version_info
    print(f"当前Python版本: {version.major}.{version.minor}.{version.micro}")
    
    if version.major < 3 or (version.major == 3 and version.minor < 8):
        print("❌ 需要Python 3.8或更高版本")
        return False
    
    print("✓ Python版本符合要求")
    return True


def install_dependencies():
    """安装依赖"""
    print_step(2, "安装依赖包")
    print("这可能需要几分钟时间...")
    
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("✓ 依赖安装完成")
        return True
    except subprocess.CalledProcessError:
        print("❌ 依赖安装失败")
        return False


def setup_env_file():
    """设置环境变量文件"""
    print_step(3, "配置环境变量")
    
    if os.path.exists(".env"):
        print("⚠️  .env 文件已存在")
        response = input("是否覆盖？(y/n): ").strip().lower()
        if response not in ['y', 'yes']:
            print("保持现有配置")
            return True
    
    # 创建.env文件
    with open(".env.example", "r") as f:
        template = f.read()
    
    print("\n请输入您的 Kimi/Moonshot API密钥：")
    print("（可以稍后在.env文件中手动修改）")
    api_key = input("API Key: ").strip()
    
    if not api_key:
        print("⚠️  未输入API密钥，使用默认模板")
        api_key = "your_kimi_api_key_here"
    
    env_content = template.replace("your_kimi_api_key_here", api_key)
    
    with open(".env", "w") as f:
        f.write(env_content)
    
    print("✓ .env 文件已创建")
    
    if api_key == "your_kimi_api_key_here":
        print("\n⚠️  请编辑 .env 文件，填入有效的API密钥")
    
    return True


def setup_ipykernel():
    """设置Jupyter Kernel"""
    print_step(4, "配置Jupyter Kernel")
    
    try:
        subprocess.check_call([sys.executable, "-m", "ipykernel", "install", "--user"])
        print("✓ Jupyter Kernel配置完成")
        return True
    except subprocess.CalledProcessError:
        print("⚠️  Jupyter Kernel配置失败（非关键错误）")
        return True


def create_output_dir():
    """创建输出目录"""
    print_step(5, "创建输出目录")
    
    os.makedirs("outputs", exist_ok=True)
    print("✓ 输出目录已创建")
    return True


def run_test():
    """询问是否运行测试"""
    print_step(6, "测试设置")
    
    response = input("\n是否立即运行测试？(y/n): ").strip().lower()
    if response in ['y', 'yes']:
        print("\n启动主程序...\n")
        try:
            subprocess.call([sys.executable, "main.py"])
        except KeyboardInterrupt:
            print("\n测试被中断")
    else:
        print("\n稍后可运行: python main.py")


def main():
    """主函数"""
    print("""
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║        桁架结构分析AI智能体 - 快速设置                       ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
""")
    
    steps = [
        ("检查Python版本", check_python_version),
        ("安装依赖", install_dependencies),
        ("配置环境变量", setup_env_file),
        ("配置Jupyter Kernel", setup_ipykernel),
        ("创建输出目录", create_output_dir),
    ]
    
    for step_name, step_func in steps:
        try:
            if not step_func():
                print(f"\n❌ {step_name} 失败")
                print("设置未完成，请检查错误信息")
                return
        except Exception as e:
            print(f"\n❌ {step_name} 时发生错误: {e}")
            import traceback
            traceback.print_exc()
            return
    
    print(f"\n{'='*60}")
    print("✅ 设置完成！")
    print('='*60)
    print("\n下一步：")
    print("1. 确保 .env 文件中的API密钥正确")
    print("2. 运行: python main.py")
    print("3. 查看 USAGE.md 了解详细使用说明\n")
    
    run_test()


if __name__ == "__main__":
    main()
