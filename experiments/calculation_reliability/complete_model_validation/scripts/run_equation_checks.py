from __future__ import annotations

import argparse
import json
from pathlib import Path

from reliability_utils import (
    CASES,
    equation_checks,
    equilibrium_checks,
    read_json,
    validation_root,
    write_json,
)


def _run_case(case_name: str, output_root: Path) -> dict:
    case_dir = output_root / case_name
    model = read_json(case_dir / "completed_model.json")
    results = read_json(case_dir / "framework_results.json")
    eq = equation_checks(model, results)
    bal = equilibrium_checks(model, results)
    write_json(case_dir / "equation_checks.json", eq)
    write_json(case_dir / "equilibrium_checks.json", bal)
    return {
        "equation_passed": eq["passed"],
        "equilibrium_passed": bal["passed"],
        "free_equation_residual_inf": eq["free_equation_residual_inf"],
        "energy_relative_error": eq["energy_relative_error"],
        "overall_balance_max_abs": bal["max_abs_residual"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Check FE equation consistency and whole-structure equilibrium.")
    parser.add_argument("--output-root", default=str(validation_root()))
    args = parser.parse_args()

    output_root = Path(args.output_root)
    summary = {"cases": {}}
    for case_name in CASES:
        summary["cases"][case_name] = _run_case(case_name, output_root)
    write_json(output_root / "equation_and_equilibrium_summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
