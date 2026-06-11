import json
import unittest
from contextlib import redirect_stdout
from io import StringIO

from tools.terminal_display import display_derivation, display_plan, user_facing_stdout


class TerminalDisplayTests(unittest.TestCase):
    def test_user_facing_stdout_removes_structured_result_json(self):
        payload = {
            "node_displacements": [{"node_id": 1, "ux": 0.0, "uy": 0.0}],
            "member_forces": [{"member_id": 1, "force": 12.3}],
        }
        stdout = (
            "计算完成\n"
            "STRUCTURE_RESULT_JSON:"
            + json.dumps(payload, ensure_ascii=False)
            + "\n后续说明"
        )

        cleaned = user_facing_stdout(stdout)

        self.assertIn("计算完成", cleaned)
        self.assertIn("后续说明", cleaned)
        self.assertNotIn("STRUCTURE_RESULT_JSON", cleaned)
        self.assertNotIn("node_displacements", cleaned)

    def test_user_facing_stdout_hides_preload_noise(self):
        cleaned = user_facing_stdout("Libraries preloaded successfully\n计算完成")

        self.assertEqual(cleaned, "计算完成")

    def test_display_plan_hides_internal_json_parse_error(self):
        plan = {
            "method": "direct_stiffness_method",
            "node_count": 45,
            "member_count": 72,
            "dof_per_node": 3,
            "dof_labels": ["ux", "uy", "theta"],
            "total_dof": 135,
            "required_steps": ["build_global_dof_mapping"],
            "expected_outputs": ["node_displacements"],
            "warnings": [
                "LLM规划JSON解析失败，使用默认规划: Expecting ',' delimiter: line 25 column 58 (char 917)"
            ],
        }

        buffer = StringIO()
        with redirect_stdout(buffer):
            display_plan(plan)

        output = buffer.getvalue()
        self.assertIn("已自动采用内置标准求解方案", output)
        self.assertNotIn("Expecting ',' delimiter", output)
        self.assertNotIn("LLM规划JSON解析失败", output)

    def test_display_derivation_hides_latex_formulas(self):
        derivation = {
            "structure_type": "plane_frame",
            "method": "direct_stiffness_method",
            "dof_per_node": 3,
            "element_stiffness": {
                "global_latex": r"\mathbf{K}^e = \mathbf{T}^T \mathbf{k}^e_{\text{local}} \mathbf{T}",
            },
            "boundary_conditions": {
                "latex": r"\begin{bmatrix} \mathbf{K}_{ff} & \mathbf{K}_{fc} \end{bmatrix}",
            },
        }

        buffer = StringIO()
        with redirect_stdout(buffer):
            display_derivation(derivation)

        output = buffer.getvalue()
        self.assertIn("推导内容：已完成", output)
        self.assertIn("平面刚架", output)
        self.assertNotIn(r"\mathbf", output)
        self.assertNotIn(r"\begin", output)
        self.assertNotIn("K}_{ff", output)

    def test_user_facing_stdout_hides_latex_formula_lines(self):
        cleaned = user_facing_stdout(
            "计算完成\n"
            r"\mathbf{K}^e = \mathbf{T}^T \mathbf{k}^e_{\text{local}} \mathbf{T}"
            "\n节点1位移很小"
        )

        self.assertEqual(cleaned, "计算完成\n节点1位移很小")

    def test_user_facing_stdout_hides_matrix_array_lines(self):
        cleaned = user_facing_stdout("计算完成\n[[1.0, 2.0], [3.0, 4.0]]\n反力已计算")

        self.assertEqual(cleaned, "计算完成\n反力已计算")


if __name__ == "__main__":
    unittest.main()
