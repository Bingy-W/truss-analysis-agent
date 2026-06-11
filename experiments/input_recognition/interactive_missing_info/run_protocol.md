# 输入缺失交互验证运行协议

本协议用于约束后续每一次输入识别算例运行，保证实验过程不是预设答案回填，而是真实交互验证。

## 核心原则

1. `ground_truth.json` 只用于最终验收，不参与首轮解析、澄清问题生成或二轮补充生成。
2. `interactions.json` 只提供 `initial_input`、缺失类别、期望反馈关注点和最终验收项。
3. 每次运行必须先提交 `initial_input`，并记录框架实际返回的澄清内容。
4. 二轮补充必须根据本次实际澄清问题组织，不允许使用固定模板或预设补充答案。
5. 如果框架没有问到关键缺失项，不允许实验者主动补入该项标准答案，应记录为反馈未命中。
6. 如果框架在信息不足时直接生成完整 JSON，应检查是否存在默认假设或错误推断，不能只按最终 JSON 正确与否判定交互成功。

## 运行步骤

1. 读取某个交互样本的 `initial_input`。
2. 只运行输入解析与澄清环节，不运行求解、Abaqus、代码生成或报告节点。
3. 保存首轮输出：
   - `clarification_needed`
   - `clarification_message`
   - `clarification_questions`
   - `model_draft`
   - `completeness_diagnostic`
   - `parsed_problem`
4. 根据本次 `clarification_questions` 组织 `actual_supplement_input`。
5. 为每条补充写明 `supplement_basis`，说明该补充对应哪一个实际问题。
6. 将“首轮输入 + 首轮实际问题 + 二轮实际补充”送回解析节点。
7. 使用 `ground_truth.json` 进行最终 JSON 一致性验收。

## 运行日志最低要求

每个交互样本的运行日志至少包含：

```json
{
  "interaction_id": "...",
  "initial_input": "...",
  "first_turn_feedback": {
    "clarification_needed": true,
    "clarification_message": "...",
    "clarification_questions": []
  },
  "actual_supplement_input": "...",
  "supplement_basis": [
    {
      "question_index": 1,
      "question_summary": "...",
      "supplement_summary": "..."
    }
  ],
  "second_turn_result": {
    "validation_passed": true,
    "node_count": 0,
    "member_count": 0,
    "support_count": 0,
    "load_count": 0
  },
  "acceptance_checks": {
    "overall_acceptance": true
  },
  "failure_reason": null
}
```

## 判定说明

- 首轮澄清是否成功，按实际反馈是否命中 `missing_fields` 和 `expected_feedback_points` 判定。
- 二轮 JSON 是否成功，按 `acceptance_checks` 与 `ground_truth.json` 一致性判定。
- 若二轮 JSON 正确但首轮未触发关键澄清，应在论文中单独标注为“最终 JSON 通过，但交互澄清未充分体现”。
- 若首轮反馈正确但二轮 JSON 失败，应记录为“规则展开或结构化映射失败”。
