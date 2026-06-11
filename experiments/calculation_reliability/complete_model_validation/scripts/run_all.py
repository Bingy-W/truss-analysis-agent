from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from reliability_utils import validation_root, write_json


def _run(script: str, output_root: Path, extra: list[str] | None = None) -> None:
    command = [sys.executable, str(Path(__file__).resolve().parent / script), "--output-root", str(output_root)]
    if extra:
        command.extend(extra)
    print("\n>>>", " ".join(command))
    subprocess.run(command, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run second-layer calculation reliability validation.")
    parser.add_argument("--output-root", default=str(validation_root()))
    parser.add_argument("--input-log", default=None)
    parser.add_argument("--skip-abaqus", action="store_true", help="Do not run Abaqus; preserve placeholders and comparison scripts.")
    args = parser.parse_args()

    output_root = Path(args.output_root)
    extract_extra = ["--input-log", args.input_log] if args.input_log else []
    _run("extract_completed_models.py", output_root, extract_extra)
    _run("run_framework_calculation.py", output_root)
    _run("run_equation_checks.py", output_root)
    _run("compare_with_abaqus.py", output_root)

    write_json(
        output_root / "run_all_summary.json",
        {
            "status": "completed",
            "skip_abaqus": bool(args.skip_abaqus),
            "note": "Abaqus was not invoked by run_all.py. Use abaqus_scripts/run_abaqus_all.ps1 and compare_with_abaqus.py for independent numerical comparison.",
        },
    )


if __name__ == "__main__":
    main()
