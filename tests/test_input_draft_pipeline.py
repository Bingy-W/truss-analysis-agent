import unittest

from agents.nodes.parse_node import parse_problem_node
from tools.input_validator import validate_parsed_problem
from tools.model_completeness import diagnose_model_draft
from tools.model_draft import normalize_model_draft
from tools.model_expander import expand_model_draft


class _FakeResponse:
    def __init__(self, content):
        self.content = content


class _FakeLLM:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def invoke(self, messages):
        self.calls.append(messages)
        return _FakeResponse(self.responses.pop(0))


class InputDraftPipelineTests(unittest.TestCase):
    def test_grid_truss_draft_expands_to_existing_parsed_problem_shape(self):
        draft = normalize_model_draft(
            {
                "structure_type": "plane_truss",
                "geometry_spec": {
                    "span_count": 4,
                    "level_count": 4,
                    "span_length": 4.0,
                    "level_height": 3.0,
                },
                "topology_spec": {
                    "horizontal": "all_adjacent",
                    "vertical": "all_adjacent",
                    "diagonal": {
                        "pattern": "single_diagonal",
                        "direction": "lower_left_to_upper_right",
                    },
                },
                "support_spec": {
                    "supports": [
                        {"node_id": 1, "type": "pinned"},
                        {"node_id": 5, "type": "roller"},
                    ]
                },
                "load_spec": {"loads": [{"node_id": 23, "fx": 0.0, "fy": -1000.0}]},
                "materials": {"E": 2.1e11},
                "sections": {"A": 0.01},
            }
        )

        model, errors = expand_model_draft(draft)
        normalized, validation = validate_parsed_problem(model)

        self.assertEqual(errors, [])
        self.assertTrue(validation["passed"])
        self.assertEqual(len(normalized["nodes"]), 25)
        self.assertEqual(len(normalized["members"]), 56)

    def test_nonuniform_spacing_generates_coordinates(self):
        draft = normalize_model_draft(
            {
                "structure_type": "plane_truss",
                "geometry_spec": {
                    "span_lengths": [3.0, 5.0],
                    "level_heights": [2.0],
                },
                "topology_spec": {
                    "members": [
                        {"id": 1, "node1": 1, "node2": 2},
                        {"id": 2, "node1": 2, "node2": 3},
                    ]
                },
                "support_spec": {"supports": [{"node_id": 1, "type": "pinned"}]},
                "load_spec": {"loads": [{"node_id": 3, "fx": 0.0, "fy": -100.0}]},
                "materials": {"E": 2.1e11},
                "sections": {"A": 0.01},
            }
        )

        model, errors = expand_model_draft(draft)

        self.assertEqual(errors, [])
        self.assertEqual(
            [(node["id"], node["x"], node["y"]) for node in model["nodes"]],
            [(1, 0.0, 0.0), (2, 3.0, 0.0), (3, 8.0, 0.0), (4, 0.0, 2.0), (5, 3.0, 2.0), (6, 8.0, 2.0)],
        )

    def test_missing_geometry_produces_diagnostic(self):
        draft = normalize_model_draft(
            {
                "structure_type": "plane_truss",
                "geometry_spec": {"span_count": 4, "level_count": 4},
                "topology_spec": {"horizontal": "all_adjacent"},
                "support_spec": {"supports": [{"node_id": 1, "type": "pinned"}]},
                "load_spec": {"loads": [{"node_id": 2, "fx": 0.0, "fy": -100.0}]},
                "materials": {"E": 2.1e11},
                "sections": {"A": 0.01},
            }
        )

        _model, errors = expand_model_draft(draft)
        diagnostic = diagnose_model_draft(draft, errors=errors)

        self.assertFalse(diagnostic["can_build_final_json"])
        self.assertTrue(any(item["category"] == "geometry" for item in diagnostic["missing_items"]))

    def test_parse_node_keeps_complete_input_inside_parse_node(self):
        llm = _FakeLLM(
            [
                """
                {
                  "structure_type": "plane_truss",
                  "geometry_spec": {"nodes": [{"id": 1, "x": 0, "y": 0}, {"id": 2, "x": 1, "y": 0}]},
                  "topology_spec": {"members": [{"id": 1, "node1": 1, "node2": 2}]},
                  "support_spec": {"supports": [{"node_id": 1, "type": "pinned"}]},
                  "load_spec": {"loads": [{"node_id": 2, "fx": 0, "fy": -100}]},
                  "materials": {"E": 210000000000},
                  "sections": {"A": 0.01},
                  "clarification_needed": false,
                  "clarification_questions": []
                }
                """
            ]
        )

        result = parse_problem_node({"user_input": "一个两节点桁架"}, llm)

        self.assertFalse(result["clarification_needed"])
        self.assertTrue(result["parsed_validation"]["passed"])
        self.assertEqual(len(result["parsed_problem"]["nodes"]), 2)
        self.assertEqual(len(llm.calls), 1)

    def test_parse_node_uses_llm_for_user_facing_clarification(self):
        llm = _FakeLLM(
            [
                """
                {
                  "structure_type": "plane_truss",
                  "geometry_spec": {"span_count": 4, "level_count": 4},
                  "topology_spec": {},
                  "support_spec": {},
                  "load_spec": {},
                  "materials": {},
                  "sections": {},
                  "clarification_needed": true,
                  "clarification_questions": ["缺少几何尺寸和构件布置"]
                }
                """,
                """
                {
                  "clarification_message": "我已经识别到这是一个4跨4层桁架，但还不能唯一建模。",
                  "clarification_questions": ["请补充各跨长度和各层高度。", "请说明水平杆、竖杆和斜腹杆如何布置。"]
                }
                """,
            ]
        )

        result = parse_problem_node({"user_input": "4跨4层桁架"}, llm)

        self.assertTrue(result["clarification_needed"])
        self.assertIn("4跨4层", result["clarification_message"])
        self.assertEqual(len(result["clarification_questions"]), 2)
        self.assertEqual(len(llm.calls), 2)


if __name__ == "__main__":
    unittest.main()
