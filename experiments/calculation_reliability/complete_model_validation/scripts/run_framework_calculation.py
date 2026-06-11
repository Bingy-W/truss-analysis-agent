from __future__ import annotations

import argparse
import json
from pathlib import Path

from reliability_utils import CASES, read_json, solve_model, validation_root, write_json


def _run_case(case_name: str, output_root: Path) -> dict:
    case_dir = output_root / case_name
    model_path = case_dir / "completed_model.json"
    model = read_json(model_path)
    result = solve_model(model)
    result["source_model"] = str(model_path)
    result["case_name"] = case_name
    write_json(case_dir / "framework_results.json", result)
    return {
        "case_name": case_name,
        "structure_type": result["case_structure_type"],
        "node_displacement_count": len(result["node_displacements"]),
        "support_reaction_count": len(result["support_reactions"]),
        "element_result_count": len(result["element_results"]),
        "free_equation_residual_inf": result["stiffness_checks"]["free_equation_residual_inf"],
        "condition_number": result["stiffness_checks"]["condition_number"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run framework-side finite element calculations on completed models.")
    parser.add_argument("--output-root", default=str(validation_root()))
    args = parser.parse_args()

    output_root = Path(args.output_root)
    summary = {"cases": {}}
    for case_name in CASES:
        summary["cases"][case_name] = _run_case(case_name, output_root)
    write_json(output_root / "framework_calculation_summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
