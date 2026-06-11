# 杆系结构分析AI智能体

基于 Kimi K2.6 和 LangGraph 的平面桁架与平面刚架有限元分析智能体系统。

## ✨ 功能特性

- 🤖 **自然语言输入**：通过对话描述桁架或刚架结构，无需编程知识
- 📐 **自动理论推导**：生成完整的力学分析过程和LaTeX公式
- 💻 **代码自动生成**：创建可执行的Python分析代码（NumPy + Matplotlib）
- ✅ **智能验证**：自动检查结构化结果、刚度矩阵性质、平衡条件，错误时反馈并重试
- 📊 **可视化报告**：生成包含受力图和内力标注的Markdown报告
- 📄 **PDF/HTML导出**：自动导出PDF专业报告（含LaTeX公式渲染），失败时回退HTML
- 🔄 **多步工作流**：LangGraph状态机管理8个处理节点
- 🛡️ **安全执行**：Jupyter Kernel隔离环境，预加载NumPy/Matplotlib
- ❓ **连续澄清**：遇到缺失材料、截面、荷载或支座信息时主动追问并继续分析

## 🎯 核心能力

### 四大连续功能

1. **杆系信息输入** - 自然语言解析为结构化数据（节点、杆件、荷载、支座、材料、截面）
2. **理论公式推导** - 应用有限元直接刚度法，生成完整推导过程（LaTeX格式）
3. **代码编写实现** - 自动生成NumPy矩阵分析代码，Matplotlib绘制受力图
4. **分析报告撰写** - 汇总推导、计算、验证结果，生成专业Markdown报告

### 工作流程

```
用户输入 → 问题解析 → 澄清(如需) → 求解规划 → 理论推导 → 
代码生成 → 执行计算 → 结果验证 → [重试或报告] → 完成
```

## 📦 安装

### 前置要求

- Python 3.8+
- Kimi/Moonshot API密钥（Kimi Open Platform）

### 可选依赖（用于PDF导出）

**推荐安装以获得最佳报告体验：**

1. **Pandoc**（Markdown转PDF）
   - 从 [pandoc.org](https://pandoc.org/installing.html) 下载安装

2. **MiKTeX**（LaTeX引擎，用于公式渲染）
   - Windows: 从 [miktex.org](https://miktex.org/download) 下载安装
   - 或使用清华镜像：[镜像站](https://mirrors.tuna.tsinghua.edu.cn/github-release/MiKTeX/miktex/)

**说明：**
- ✅ 如已安装Pandoc和MiKTeX：自动生成高质量PDF报告
- ⚠️ 如缺少LaTeX引擎：自动回退到HTML报告（公式同样完美渲染）
- ℹ️ 如两者都没有：仅生成Markdown报告（仍可查看所有内容）

### 快速安装

1. **克隆或下载项目**
```bash
git clone https://github.com/Bingy-W/truss-analysis-agent.git
cd truss-analysis-agent
```

2. **运行自动安装脚本**
```bash
python setup.py
```

该脚本会自动：
- 检查Python版本
- 安装所有依赖
- 配置环境变量
- 设置Jupyter Kernel
- 创建输出目录

### 手动安装

如果自动安装失败，可以手动执行：

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置API密钥
cp .env.example .env
# 编辑 .env 文件，填入你的 KIMI_API_KEY

# 3. 安装Jupyter Kernel
python -m ipykernel install --user

# 4. 验证安装
python check_project.py
```

## 🚀 使用方法

### 启动程序

```bash
python main.py
```

### 输入示例

#### 示例1：简单三角形桁架
```
一个三角形桁架，底边水平长度3米，高度2米，
左端为固定支座，右端为滚动支座，在顶点施加向下100N的力
```

#### 示例2：使用精确坐标
```
分析桁架结构：
- 节点1在(0,0)，固定支座
- 节点2在(4,0)，滚动支座  
- 节点3在(2,3)
- 杆件连接：1-2, 1-3, 2-3
- 节点3受向下200N的力
- E=2.1e11 Pa，A=0.01 m^2
```

#### 示例3：使用预定义示例
```bash
python examples.py  # 查看并选择测试示例
```

### 输出结果

分析完成后生成：
```
outputs/
└── analysis_20260105_143022/
    ├── report.md                    # Markdown源文件
    ├── report.pdf                   # PDF专业报告（优先）
    ├── report.html                  # HTML备用报告（PDF失败时）
    └── images/
        └── force_diagram.png        # 结构受力图
```

报告包含：
- 📋 问题描述和结构参数
- 🔬 详细理论推导（LaTeX公式完美渲染）
- 💻 生成的计算代码
- 📊 计算结果表格
- 🖼️ 可视化受力图（嵌入PDF）
- ✅ 验证结果
- 📝 结论和建议

## 📁 项目结构

```
agent/
├── main.py                      # 主程序入口（CLI交互）
├── setup.py                     # 自动安装脚本
├── examples.py                  # 预定义测试示例
├── requirements.txt             # Python依赖
├── .env.example                 # 环境变量模板
├── README.md                    # 项目说明
├── USAGE.md                     # 详细使用指南
│
├── agents/                      # Agent核心模块
│   ├── workflow.py              # LangGraph状态机定义
│   └── nodes/                   # 8个处理节点
│       ├── parse_node.py        # 1. 解析自然语言输入
│       ├── clarify_node.py      # 2. 处理澄清请求
│       ├── plan_node.py         # 3. 制定求解方案
│       ├── derive_node.py       # 4. 理论推导
│       ├── generate_code_node.py# 5. 生成Python代码
│       ├── execute_node.py      # 6. 执行代码
│       ├── verify_node.py       # 7. 验证结果
│       └── report_node.py       # 8. 生成报告
│
├── tools/                       # 工具函数
│   ├── code_executor.py         # Jupyter Kernel代码执行器
│   └── validator.py             # 结果验证器
│
├── prompts/                     # 提示词模板
│   ├── system_prompts.py        # 系统提示词（含结构力学知识）
│   └── few_shot_examples.py     # Few-shot示例
│
└── outputs/                     # 输出目录（自动创建）
    └── analysis_YYYYMMDD_HHMMSS/
        ├── report.md
        └── images/
```

## 🔧 技术栈

| 类别 | 技术 | 用途 |
|------|------|------|
| **LLM** | Kimi K2.6 | 推理、推导、代码生成 |
| **工作流引擎** | LangGraph | 状态机管理、节点编排 |
| **AI框架** | LangChain | LLM封装、提示词管理 |
| **数值计算** | NumPy | 矩阵运算、方程求解 |
| **符号计算** | SymPy | 符号推导、方程化简 |
| **可视化** | Matplotlib | 绘制受力图、变形图 |
| **代码执行** | Jupyter Kernel | 安全隔离的代码执行环境 |
| **报告导出** | Pandoc + XeLaTeX | Markdown→PDF转换，LaTeX渲染 |
| **配置管理** | python-dotenv | 环境变量加载 |

### 为什么选择 Kimi K2.6？

- ✅ **强大的推理能力**：理解复杂的结构力学问题
- ✅ **优秀的代码生成**：生成高质量、可执行的Python代码
- ✅ **长上下文窗口**：支持完整的推导过程和大型桁架
- ✅ **成本效益平衡**：性能强大且价格合理

## 🎓 技术亮点

### 1. LangGraph状态机设计

使用状态图管理复杂工作流，支持：
- ✨ 条件分支（澄清 vs 继续）
- 🔄 错误重试（验证失败自动重新规划）
- 📝 状态持久化（完整的中间结果记录）

### 2. 专业提示词工程

- 📚 内置有限元直接刚度法知识（桁架杆单元、刚架梁柱单元、边界条件处理）
- 📖 Few-shot学习（完整案例示范）
- 🎯 任务分解（每个节点专注单一职责）

### 3. 安全代码执行

- 🛡️ Jupyter Kernel隔离进程
- ⏱️ 超时控制（默认30秒）
- 📦 预加载库（减少执行时间）
- 🚫 限制文件IO（增强安全性）

### 4. 智能验证机制

- ✓ 结构化结果字段检验
- ✓ 刚度矩阵对称性与约束后可解性检验
- ✓ 节点平衡检验（桁架，ΣF=0）
- ✓ 整体平衡检验
- ✓ 物理合理性判断
- ✓ 失败时详细反馈

## ⚙️ 配置选项

在`.env`文件中可配置：

```env
# API配置
KIMI_API_KEY=your_kimi_api_key_here
KIMI_API_BASE_URL=https://api.moonshot.ai/v1
KIMI_MODEL_NAME=kimi-k2.6
KIMI_MAX_TOKENS=8192
KIMI_THINKING=disabled

# 执行设置
CODE_EXECUTION_TIMEOUT=30    # 代码执行超时（秒）
MAX_RETRY_COUNT=2            # 最大重试次数

# 输出设置
OUTPUT_DIR=outputs           # 输出目录
```

## 🚨 故障排除

### 常见问题

**Q: API密钥错误**
```
❌ 错误：未找到有效的 KIMI_API_KEY
```
**A:** 编辑`.env`文件，填入有效的 Kimi/Moonshot API 密钥

**Q: 依赖安装失败**  
**A:** 运行 `pip install -r requirements.txt`

**Q: Jupyter Kernel启动失败**  
**A:** 运行 `python -m ipykernel install --user`

**Q: PDF生成失败，只有HTML**  
**A:** 安装MiKTeX LaTeX引擎：
```bash
# Windows 下载安装器
https://mirrors.tuna.tsinghua.edu.cn/github-release/MiKTeX/miktex/
# 或访问官网
https://miktex.org/download
```

**Q: Pandoc未找到**  
**A:** 从 [pandoc.org](https://pandoc.org/installing.html) 安装

更多问题请查看 [USAGE.md](USAGE.md)


## 📄 许可证

本项目采用 MIT 许可证

## 🙏 致谢

- [Kimi API Platform](https://platform.kimi.ai/) - Kimi K2.6 API
- [LangChain](https://www.langchain.com/) - AI应用开发框架
- [LangGraph](https://langchain-ai.github.io/langgraph/) - 工作流状态机

---

**⭐ 如果这个项目对你有帮助，请给个Star支持！**
