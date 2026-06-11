from __future__ import annotations

import argparse
import json
from pathlib import Path

from reliability_utils import CASES, compare_result_sets, read_json, validation_root, write_csv, write_json


CSV_FIELDS = ["case", "category", "id", "field", "abs_error", "rel_error"]


def _ensure_placeholder(case_dir: Path, case_name: str) -> Path:
    path = case_dir / "abaqus_results.json"
    if not path.exists():
        write_json(
            path,
            {
                "case_name": case_name,
                "status": "not_run",
                "reason": "尚未生成 Abaqus 结果。请先运行 abaqus_scripts/run_abaqus_all.ps1，并使用 abaqus_scripts/extract_abaqus_results.py 提取数值结果。",
            },
        )
    return path


def _run_case(case_name: str, output_root: Path) -> dict:
    case_dir = output_root / case_name
    framework = read_json(case_dir / "framework_results.json")
    abaqus = read_json(_ensure_placeholder(case_dir, case_name))
    comparison = compare_result_sets(framework, abaqus, case_name)
    rows = comparison.pop("rows", [])
    write_json(case_dir / "comparison_metrics.json", comparison)
    write_csv(case_dir / "comparison_metrics.csv", [{"case": case_name, **row} for row in rows], CSV_FIELDS)
    return comparison


def main() -> None:
    parser = argparse.ArgumentParser(description="将框架计算结果与 Abaqus 数值结果 JSON 进行对比。")
    parser.add_argument("--output-root", default=str(validation_root()))
    args = parser.parse_args()

    output_root = Path(args.output_root)
    summary = {"cases": {}}
    for case_name in CASES:
        summary["cases"][case_name] = _run_case(case_name, output_root)
    write_json(output_root / "abaqus_comparison_summary.json", summary)
    _write_markdown(output_root / "abaqus_comparison_summary.md", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def _write_markdown(path: Path, summary: dict) -> None:
    labels = {
        "status": "状态",
        "reason": "原因",
        "displacement_common_count": "共同对比的节点位移数量",
        "displacement_abs_max": "节点位移最大绝对误差",
        "displacement_rel_max": "节点位移最大相对误差",
        "displacement_rel_mean": "节点位移平均相对误差",
        "reaction_common_count": "共同对比的支座反力数量",
        "reaction_abs_max": "支座反力最大绝对误差",
        "reaction_rel_max": "支座反力最大相对误差",
        "reaction_rel_mean": "支座反力平均相对误差",
        "element_axial_force_common_count": "共同对比的单元轴力数量",
        "element_axial_force_abs_max": "单元轴力最大绝对误差",
        "element_axial_force_rel_max": "单元轴力最大相对误差",
        "element_axial_force_rel_mean": "单元轴力平均相对误差",
        "frame_main_axial_threshold": "刚架主受力轴力筛选阈值",
        "frame_main_axial_common_count": "刚架主受力轴力对比数量",
        "frame_main_axial_abs_max": "刚架主受力轴力最大绝对误差",
        "frame_main_axial_rel_max": "刚架主受力轴力最大相对误差",
        "frame_main_axial_rel_mean": "刚架主受力轴力平均相对误差",
        "frame_ux_abs_max": "刚架 U1 最大绝对误差",
        "frame_ux_rel_max": "刚架 U1 最大相对误差",
        "frame_ux_rel_mean": "刚架 U1 平均相对误差",
        "frame_uy_abs_max": "刚架 U2 最大绝对误差",
        "frame_uy_rel_max": "刚架 U2 最大相对误差",
        "frame_uy_rel_mean": "刚架 U2 平均相对误差",
    }
    lines = [
        "# Abaqus 独立结果对比摘要",
        "",
        "本文件用于记录框架侧计算结果与 Abaqus 数值导出结果之间的对比。",
        "当算例目录中存在 `abaqus_results.json` 时，脚本会读取该文件并生成误差指标；如果尚未运行 Abaqus，则保留可复现的占位记录。",
        "",
    ]
    for case_name, metrics in summary["cases"].items():
        lines.append(f"## {case_name}")
        lines.append("")
        lines.append(f"- 状态: `{metrics.get('status')}`")
        if metrics.get("status") == "skipped":
            lines.append(f"- 原因: {metrics.get('reason')}")
        else:
            for key, value in metrics.items():
                if key not in {"case", "status"}:
                    lines.append(f"- {labels.get(key, key)}: {value}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
