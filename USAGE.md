"""
使用指南和快速入门
"""

# 快速开始

## 1. 安装依赖

```bash
pip install -r requirements.txt
```

## 2. 配置API密钥

复制 `.env.example` 为 `.env`，并填入你的 Anthropic API 密钥：

```bash
cp .env.example .env
```

编辑 `.env` 文件：
```
ANTHROPIC_API_KEY=your_actual_api_key_here
```

## 3. 运行程序

```bash
python main.py
```

## 4. 输入示例

### 示例1：简单三角形桁架
```
一个三角形桁架，节点1在原点(0,0)为固定支座，
节点2在(3,0)为滚动支座，节点3在(1.5,2)，
在节点3施加向下100N的力
```

### 示例2：复杂桁架
```
分析一个桁架结构：
- 节点1在(0,0)，固定支座
- 节点2在(4,0)，铰支座  
- 节点3在(2,3)
- 节点4在(4,3)
- 杆件连接：1-2, 1-3, 2-3, 2-4, 3-4
- 节点3受向下200N的力
- 节点4受水平向右100N的力
```

## 工作流程

程序会自动执行以下步骤：

1. **问题解析** - 从自然语言提取结构化数据
2. **求解规划** - 选择合适的分析方法（节点法/截面法）
3. **理论推导** - 生成详细的力学推导过程（LaTeX格式）
4. **代码生成** - 自动生成NumPy实现的计算代码
5. **执行计算** - 在隔离的Jupyter Kernel中安全执行
6. **结果验证** - 检查节点平衡，验证计算正确性
7. **报告生成** - 生成包含可视化的Markdown报告

## 输出结果

分析完成后，会在 `outputs/analysis_YYYYMMDD_HHMMSS/` 目录下生成：

- `report.md` - 完整分析报告（包含推导过程、计算结果、验证信息）
- `images/force_diagram.png` - 桁架受力图（杆件内力标注）

## 故障排除

### 1. API密钥错误
```
❌ 错误：未找到有效的 ANTHROPIC_API_KEY
```
**解决方案**：检查 `.env` 文件中的API密钥是否正确

### 2. 依赖缺失
```
ModuleNotFoundError: No module named 'xxx'
```
**解决方案**：运行 `pip install -r requirements.txt`

### 3. Jupyter Kernel启动失败
```
Kernel启动超时
```
**解决方案**：
- 确保已安装 `jupyter-client` 和 `ipykernel`
- 运行 `python -m ipykernel install --user`

### 4. 验证失败
如果计算结果未通过验证，智能体会自动重试（最多2次）。如果仍然失败，会在报告中标注警告。

## 高级用法

### 自定义超时时间

在 `.env` 文件中修改：
```
CODE_EXECUTION_TIMEOUT=60  # 增加到60秒
```

### 调整重试次数

```
MAX_RETRY_COUNT=3  # 最多重试3次
```

### 切换模型

```
MODEL_NAME=claude-3-5-sonnet-20241022
```

## 技术架构

- **LLM**: Claude 3.5 Sonnet（推理能力强，代码生成质量高）
- **工作流引擎**: LangGraph（状态机管理）
- **计算库**: NumPy, SciPy, SymPy
- **可视化**: Matplotlib
- **代码执行**: Jupyter Kernel（安全隔离）

## 限制和注意事项

1. **结构类型**：目前仅支持平面静定桁架
2. **验证精度**：自动验证基于数值方法，可能存在舍入误差
3. **API成本**：每次分析需调用多次Claude API，注意控制成本
4. **执行安全**：代码在Jupyter Kernel中执行，相对安全但仍需注意

## 未来扩展

可通过以下方式扩展功能：

1. **添加RAG知识库**：集成结构力学教材和案例库
2. **支持更复杂结构**：平面超静定、空间桁架
3. **增强可视化**：应力云图、动画展示
4. **Web界面**：使用Streamlit/Gradio构建Web UI

## 获取帮助

如遇问题，请检查：
1. 控制台输出的错误信息
2. 生成的报告中的警告信息
3. `.log` 日志文件（如有）

## 贡献

欢迎提交Issue和Pull Request！
