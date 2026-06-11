import unittest

from agents.nodes.derive_node import derive_equations_node


class _FailingLLM:
    def invoke(self, _messages):
        raise RuntimeError("Connection error.")


class DeriveNodeTests(unittest.TestCase):
    def test_connection_error_uses_default_derivation(self):
        state = {
            "solution_plan": {"method": "direct_stiffness_method"},
            "parsed_problem": {
                "structure_type": "plane_frame",
                "nodes": [{"id": 1, "x": 0.0, "y": 0.0}, {"id": 2, "x": 1.0, "y": 0.0}],
                "members": [{"id": 1, "node1": 1, "node2": 2}],
            },
        }

        result = derive_equations_node(state, _FailingLLM())

        self.assertEqual(result["derivation"]["structure_type"], "plane_frame")
        self.assertEqual(result["derivation_validation"]["error_type"], "llm_connection_error")
        self.assertIn("element_stiffness", result["derivation"])
        self.assertIn("coordinate_transform", result["derivation"])


if __name__ == "__main__":
    unittest.main()
