# 交互式缺失信息输入识别验证集

本目录用于论文中的输入识别可行性验证。验证对象不是完整输入的一次性解析，而是模拟真实交互中常见的信息缺失：框架应先发现缺项并提出澄清问题，再根据用户补充内容生成完整结构化 JSON。

## 算例组成

| 目录 | 算例 | 验证重点 |
|---|---|---|
| `case4_complex_truss` | 10 跨 4 层复杂桁架 | 1 个完整输入；3 个缺失交互样本：几何生成、杆件拓扑、荷载作用范围 |
| `case11_complex_frame` | 8 层 4 跨复杂刚架 | 1 个完整输入；3 个缺失交互样本：支座自由度、梁柱截面分组、楼层荷载规则 |

每个算例包含 1 个完整输入样本和 3 个交互缺失样本。完整输入用于检验信息齐全时能否直接生成结构化 JSON；缺失样本用于检验首轮澄清和二轮补全能力。

## 使用边界

本目录只保存静态算例和评判标准，不调用 LLM，不运行解析节点，不运行 Abaqus，不执行有限元求解。后续若需要自动化验证，应只比较补全后的 JSON 与 `ground_truth.json` 的完整性和一致性。

## 实验运行原则

本验证集采用真实交互原则，而不是预设二轮答案原则：

- `interactions.json` 只提供首轮缺失输入、缺失类别、期望反馈关注点和最终验收项。
- 不提供固定 `supplement_input`，也不允许从 `ground_truth.json` 反向生成二轮补充。
- 每次运行必须先记录框架本次实际返回的 `clarification_message` 和 `clarification_questions`。
- 二轮补充必须由实验者根据本次实际问题逐条组织，并在日志中记录 `supplement_basis`，说明每条补充对应了哪个实际问题。
- 如果框架没有问到关键缺失项，不允许偷偷补充标准答案；该样本应记录为“反馈未命中”或“错误推断风险”。
- `ground_truth.json` 只能用于最终 JSON 验收，不能参与澄清问题生成或二轮补充生成。

详细运行协议见 [`run_protocol.md`](run_protocol.md)。

## 验证流程

1. 使用 `initial_input` 作为首次输入。
2. 对完整输入样本，检查框架是否直接生成完整 JSON，且不触发澄清。
3. 对缺失交互样本，检查框架是否触发澄清，而不是直接进入求解。
4. 对照 `expected_feedback_points` 判断反馈是否命中缺失项。
5. 根据框架实际反馈即时组织二轮补充，并记录补充依据。
6. 使用“首轮输入 + 实际反馈 + 实际补充”重新运行解析节点。
7. 以 `ground_truth.json` 和 `acceptance_checks` 检查最终结构化 JSON。

运行日志至少应包含：

- `initial_input`
- `first_turn_feedback`
- `actual_supplement_input`
- `supplement_basis`
- `second_turn_result`
- `acceptance_checks`
- `failure_reason`，若未通过
