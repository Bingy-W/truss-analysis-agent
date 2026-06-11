from __future__ import annotations

import argparse
import json
from pathlib import Path

from reliability_utils import (
    CASES,
    LEVEL_ORDER,
    canonical_model,
    default_input_log,
    model_consistency,
    project_root,
    read_json,
    validation_root,
    write_json,
)


def _entry_model(entry):
    if entry.get("sample_kind") == "missing":
        return entry.get("second_summary", {}).get("parsed_problem")
    return entry.get("first_summary", {}).get("parsed_problem")


def _select_completed_missing(entries):
    candidates = [entry for entry in entries if entry.get("sample_kind") == "missing"]
    if not candidates:
        raise RuntimeError("no completed missing-information entries found")
    return sorted(candidates, key=lambda item: LEVEL_ORDER.get(item.get("missing_level"), 0), reverse=True)[0]


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract completed models from first-layer input-recognition run logs.")
    parser.add_argument("--input-log", default=str(default_input_log()))
    parser.add_argument("--output-root", default=str(validation_root()))
    args = parser.parse_args()

    input_log = read_json(args.input_log)
    output_root = Path(args.output_root)
    entries = input_log["entries"]
    extraction_summary = {
        "source_log": str(args.input_log),
        "cases": {},
    }

    for case_name, spec in CASES.items():
        case_entries = [entry for entry in entries if str(entry.get("sample_id", "")).startswith(spec["sample_prefix"])]
        missing_entries = [entry for entry in case_entries if entry.get("sample_kind") == "missing"]
        selected = _select_completed_missing(case_entries)
        completed_model = _entry_model(selected)
        if not isinstance(completed_model, dict):
            raise RuntimeError(f"{selected['sample_id']} does not contain a parsed_problem dict")

        signatures = {
            entry["sample_id"]: canonical_model(_entry_model(entry))
            for entry in missing_entries
            if isinstance(_entry_model(entry), dict)
        }
        first_signature = next(iter(signatures.values()))
        equivalent_samples = {
            sample_id: signature == first_signature for sample_id, signature in signatures.items()
        }
        same_case_missing_equivalent = all(equivalent_samples.values())

        ground_truth_path = project_root() / spec["ground_truth"]
        ground_truth = read_json(ground_truth_path)
        consistency = model_consistency(completed_model, ground_truth)

        case_dir = output_root / case_name
        write_json(case_dir / "completed_model.json", completed_model)
        write_json(case_dir / "model_consistency.json", {
            "selected_sample_id": selected["sample_id"],
            "selected_missing_level": selected.get("missing_level"),
            "ground_truth_path": str(ground_truth_path),
            "same_case_missing_equivalent": same_case_missing_equivalent,
            "equivalent_samples": equivalent_samples,
            "checks": consistency,
        })

        extraction_summary["cases"][case_name] = {
            "selected_sample_id": selected["sample_id"],
            "selected_missing_level": selected.get("missing_level"),
            "same_case_missing_equivalent": same_case_missing_equivalent,
            "model_consistency_passed": consistency["overall_acceptance"],
            "node_count": len(completed_model.get("nodes", [])),
            "member_count": len(completed_model.get("members") or completed_model.get("elements") or []),
            "support_count": len(completed_model.get("supports", [])),
            "load_count": len(completed_model.get("loads", [])),
        }

    write_json(output_root / "extraction_summary.json", extraction_summary)
    print(json.dumps(extraction_summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
