import json
import math
import unittest

from tools.code_validator import validate_generated_code
from tools.input_validator import validate_parsed_problem
from tools.validator import validate_results


class ValidatorTests(unittest.TestCase):
    def setUp(self):
        self.parsed_problem = {
            "nodes": [
                {"id": 1, "x": 0.0, "y": 0.0},
                {"id": 2, "x": 4.0, "y": 0.0},
                {"id": 3, "x": 2.0, "y": 3.0},
            ],
            "members": [
                {"id": 1, "node1": 1, "node2": 2},
                {"id": 2, "node1": 1, "node2": 3},
                {"id": 3, "node1": 2, "node2": 3},
            ],
            "loads": [
                {"node_id": 3, "fx": 0.0, "fy": -100.0},
            ],
            "supports": [
                {"node_id": 1, "type": "pinned"},
                {"node_id": 2, "type": "roller"},
            ],
            "structure_type": "plane_truss",
            "materials": {"E": 210_000_000_000.0},
            "sections": {"A": 0.01},
        }

    def _stdout(self, payload):
        return "计算完成\nSTRUCTURE_RESULT_JSON:" + json.dumps(payload, ensure_ascii=False)

    def _balanced_payload(self):
        diagonal_force = -100.0 * math.sqrt(13.0) / 6.0
        return {
            "node_displacements": [
                {"node_id": 1, "ux": 0.0, "uy": 0.0},
                {"node_id": 2, "ux": 6.349206349206349e-08, "uy": 0.0},
                {"node_id": 3, "ux": 3.1746031746031746e-08, "uy": -1.4516446185458164e-07},
            ],
            "member_forces": [
                {"member_id": 1, "force": 100.0 / 3.0, "sign_convention": "positive_tension"},
                {"member_id": 2, "force": diagonal_force, "sign_convention": "positive_tension"},
                {"member_id": 3, "force": diagonal_force, "sign_convention": "positive_tension"},
            ],
            "support_reactions": [
                {"node_id": 1, "rx": 0.0, "ry": 50.0},
                {"node_id": 2, "rx": 0.0, "ry": 50.0},
            ],
            "stiffness_checks": {
                "global_symmetry_error": 0.0,
                "reduced_rank": 3,
                "reduced_size": 3,
                "condition_number": 10.0,
            },
            "units": {"force": "N"},
            "tolerance": 1e-6,
        }

    def test_balanced_triangle_passes_node_and_overall_equilibrium(self):
        result = validate_results(
            self.parsed_problem,
            {"success": True, "stdout": self._stdout(self._balanced_payload()), "stderr": ""},
        )

        self.assertTrue(result["passed"])
        self.assertTrue(result["checks"]["node_equilibrium"])
        self.assertTrue(result["checks"]["overall_equilibrium"])
        self.assertTrue(result["checks"]["strain_energy_balance"])
        self.assertLessEqual(result["max_node_error"], 1e-6)
        self.assertLessEqual(result["max_overall_error"], 1e-6)
        self.assertLessEqual(result["stiffness_checks"]["energy_relative_error"], 1e-3)

    def test_inconsistent_displacement_fails_energy_balance(self):
        payload = self._balanced_payload()
        payload["node_displacements"][2]["uy"] *= 0.5

        result = validate_results(
            self.parsed_problem,
            {"success": True, "stdout": self._stdout(payload), "stderr": ""},
        )

        self.assertFalse(result["passed"])
        self.assertEqual(result["error_type"], "energy_check_failed")
        self.assertFalse(result["checks"]["strain_energy_balance"])
        self.assertTrue(any("应变能" in error for error in result["errors"]))

    def test_corrupted_member_force_fails_node_equilibrium(self):
        payload = self._balanced_payload()
        payload["member_forces"][1]["force"] += 1.0

        result = validate_results(
            self.parsed_problem,
            {"success": True, "stdout": self._stdout(payload), "stderr": ""},
        )

        self.assertFalse(result["passed"])
        self.assertFalse(result["checks"]["node_equilibrium"])
        self.assertTrue(any("节点" in error and "不平衡" in error for error in result["errors"]))

    def test_corrupted_reaction_fails_overall_equilibrium(self):
        payload = self._balanced_payload()
        payload["support_reactions"][1]["ry"] = 49.0

        result = validate_results(
            self.parsed_problem,
            {"success": True, "stdout": self._stdout(payload), "stderr": ""},
        )

        self.assertFalse(result["passed"])
        self.assertFalse(result["checks"]["overall_equilibrium"])
        self.assertTrue(any("整体竖向不平衡" in error for error in result["errors"]))

    def test_missing_structured_result_marker_fails(self):
        result = validate_results(
            self.parsed_problem,
            {"success": True, "stdout": "只有自然语言结果，没有结构化JSON", "stderr": ""},
        )

        self.assertFalse(result["passed"])
        self.assertIn("STRUCTURE_RESULT_JSON", result["feedback"])

    def test_legacy_truss_result_marker_still_supported(self):
        result = validate_results(
            self.parsed_problem,
            {"success": True, "stdout": "计算完成\nTRUSS_RESULT_JSON:" + json.dumps(self._balanced_payload(), ensure_ascii=False), "stderr": ""},
        )

        self.assertTrue(result["passed"])

    def test_nan_or_inf_output_fails(self):
        result = validate_results(
            self.parsed_problem,
            {"success": True, "stdout": "结果包含 nan\nSTRUCTURE_RESULT_JSON:{}", "stderr": ""},
        )

        self.assertFalse(result["passed"])
        self.assertIn("NaN或Inf", result["feedback"])

    def test_missing_stiffness_checks_fails(self):
        payload = self._balanced_payload()
        payload.pop("stiffness_checks")

        result = validate_results(
            self.parsed_problem,
            {"success": True, "stdout": self._stdout(payload), "stderr": ""},
        )

        self.assertFalse(result["passed"])
        self.assertEqual(result["error_type"], "stiffness_check_failed")
        self.assertFalse(result["checks"]["stiffness_symmetry"])

    def test_singular_reduced_stiffness_fails(self):
        payload = self._balanced_payload()
        payload["stiffness_checks"]["reduced_rank"] = 2

        result = validate_results(
            self.parsed_problem,
            {"success": True, "stdout": self._stdout(payload), "stderr": ""},
        )

        self.assertFalse(result["passed"])
        self.assertEqual(result["error_type"], "singular_matrix")
        self.assertFalse(result["checks"]["reduced_stiffness_solvable"])

    def test_input_validator_accepts_material_section(self):
        normalized, validation = validate_parsed_problem(self.parsed_problem)

        self.assertTrue(validation["passed"])
        self.assertEqual(normalized["analysis_model"]["structure_type"], "plane_truss")
        self.assertGreater(normalized["materials"]["E"], 0)
        self.assertGreater(normalized["sections"]["A"], 0)

    def test_input_validator_rejects_missing_material_section(self):
        problem = json.loads(json.dumps(self.parsed_problem))
        problem.pop("materials")
        problem.pop("sections")

        _normalized, validation = validate_parsed_problem(problem)

        self.assertFalse(validation["passed"])
        self.assertTrue(any("弹性模量" in error for error in validation["errors"]))
        self.assertTrue(any("截面面积" in error for error in validation["errors"]))

    def test_input_validator_rejects_member_unknown_node(self):
        problem = json.loads(json.dumps(self.parsed_problem))
        problem["members"][0]["node2"] = 99

        _normalized, validation = validate_parsed_problem(problem)

        self.assertFalse(validation["passed"])
        self.assertEqual(validation["error_type"], "invalid_input")
        self.assertTrue(any("不存在的节点" in error for error in validation["errors"]))

    def test_input_validator_rejects_missing_supports(self):
        problem = json.loads(json.dumps(self.parsed_problem))
        problem["supports"] = []

        _normalized, validation = validate_parsed_problem(problem)

        self.assertFalse(validation["passed"])
        self.assertTrue(any("支座" in error for error in validation["errors"]))

    def test_code_validator_accepts_required_structured_output(self):
        code = """
import json
analysis_result = {
    "node_displacements": [],
    "member_forces": [],
    "support_reactions": [],
    "stiffness_checks": {}
}
print("STRUCTURE_RESULT_JSON:" + json.dumps(analysis_result))
"""
        cleaned, validation = validate_generated_code(code)

        self.assertIn("STRUCTURE_RESULT_JSON", cleaned)
        self.assertTrue(validation["passed"])

    def test_code_validator_rejects_missing_structured_output(self):
        _cleaned, validation = validate_generated_code("print('done')")

        self.assertFalse(validation["passed"])
        self.assertEqual(validation["error_type"], "missing_json_output")

    def test_code_validator_rejects_syntax_error(self):
        _cleaned, validation = validate_generated_code("def broken(:\n    pass")

        self.assertFalse(validation["passed"])
        self.assertEqual(validation["error_type"], "syntax_error")

    def test_code_validator_rejects_missing_node_displacements(self):
        code = """
import json
analysis_result = {
    "member_forces": [],
    "support_reactions": [],
    "stiffness_checks": {}
}
print("STRUCTURE_RESULT_JSON:" + json.dumps(analysis_result))
"""
        _cleaned, validation = validate_generated_code(code)

        self.assertFalse(validation["passed"])
        self.assertIn("node_displacements", validation["feedback"])

    def test_plane_frame_cantilever_validates(self):
        frame_problem = {
            "structure_type": "plane_frame",
            "nodes": [
                {"id": 1, "x": 0.0, "y": 0.0},
                {"id": 2, "x": 1.0, "y": 0.0},
            ],
            "members": [
                {"id": 1, "node1": 1, "node2": 2},
            ],
            "loads": [
                {"node_id": 2, "fx": 0.0, "fy": -1000.0, "mz": 0.0},
            ],
            "supports": [
                {"node_id": 1, "type": "fixed"},
            ],
            "materials": {"E": 210_000_000_000.0},
            "sections": {"A": 0.01, "I": 1.0e-5},
        }
        payload = {
            "node_displacements": [
                {"node_id": 1, "ux": 0.0, "uy": 0.0, "theta": 0.0},
                {"node_id": 2, "ux": 0.0, "uy": -1.5873015873015872e-4, "theta": -2.3809523809523808e-4},
            ],
            "element_end_forces": [
                {"member_id": 1, "n_i": 0.0, "v_i": 1000.0, "m_i": 1000.0, "n_j": 0.0, "v_j": -1000.0, "m_j": 0.0},
            ],
            "support_reactions": [
                {"node_id": 1, "rx": 0.0, "ry": 1000.0, "mz": 1000.0},
            ],
            "stiffness_checks": {
                "global_symmetry_error": 0.0,
                "reduced_rank": 3,
                "reduced_size": 3,
                "condition_number": 100.0,
            },
            "units": {"force": "N", "moment": "N*m"},
            "tolerance": 1e-6,
        }

        result = validate_results(
            frame_problem,
            {"success": True, "stdout": self._stdout(payload), "stderr": ""},
        )

        self.assertTrue(result["passed"], result.get("feedback"))
        self.assertTrue(result["checks"]["element_end_force_coverage"])
        self.assertTrue(result["checks"]["node_equilibrium"])
        self.assertTrue(result["checks"]["overall_equilibrium"])
        self.assertTrue(result["checks"]["strain_energy_balance"])

    def test_plane_frame_corrupted_end_force_fails_node_equilibrium(self):
        frame_problem = {
            "structure_type": "plane_frame",
            "nodes": [
                {"id": 1, "x": 0.0, "y": 0.0},
                {"id": 2, "x": 1.0, "y": 0.0},
            ],
            "members": [
                {"id": 1, "node1": 1, "node2": 2},
            ],
            "loads": [
                {"node_id": 2, "fx": 0.0, "fy": -1000.0, "mz": 0.0},
            ],
            "supports": [
                {"node_id": 1, "type": "fixed"},
            ],
            "materials": {"E": 210_000_000_000.0},
            "sections": {"A": 0.01, "I": 1.0e-5},
        }
        payload = {
            "node_displacements": [
                {"node_id": 1, "ux": 0.0, "uy": 0.0, "theta": 0.0},
                {"node_id": 2, "ux": 0.0, "uy": -1.5873015873015872e-4, "theta": -2.3809523809523808e-4},
            ],
            "element_end_forces": [
                {"member_id": 1, "n_i": 0.0, "v_i": 900.0, "m_i": 1000.0, "n_j": 0.0, "v_j": -1000.0, "m_j": 0.0},
            ],
            "support_reactions": [
                {"node_id": 1, "rx": 0.0, "ry": 1000.0, "mz": 1000.0},
            ],
            "stiffness_checks": {
                "global_symmetry_error": 0.0,
                "reduced_rank": 3,
                "reduced_size": 3,
                "condition_number": 100.0,
            },
            "units": {"force": "N", "moment": "N*m"},
            "tolerance": 1e-6,
        }

        result = validate_results(
            frame_problem,
            {"success": True, "stdout": self._stdout(payload), "stderr": ""},
        )

        self.assertFalse(result["passed"])
        self.assertEqual(result["error_type"], "node_unbalanced")
        self.assertFalse(result["checks"]["node_equilibrium"])
        self.assertTrue(any("刚架节点" in error and "不平衡" in error for error in result["errors"]))

    def test_plane_frame_missing_inertia_requires_clarification(self):
        frame_problem = {
            "structure_type": "plane_frame",
            "nodes": [{"id": 1, "x": 0.0, "y": 0.0}, {"id": 2, "x": 1.0, "y": 0.0}],
            "members": [{"id": 1, "node1": 1, "node2": 2}],
            "loads": [{"node_id": 2, "fx": 0.0, "fy": -1000.0}],
            "supports": [{"node_id": 1, "type": "fixed"}],
            "materials": {"E": 210_000_000_000.0},
            "sections": {"A": 0.01},
        }

        _normalized, validation = validate_parsed_problem(frame_problem)

        self.assertFalse(validation["passed"])
        self.assertTrue(any("惯性矩" in error for error in validation["errors"]))


if __name__ == "__main__":
    unittest.main()
