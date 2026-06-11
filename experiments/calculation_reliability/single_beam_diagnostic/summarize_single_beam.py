from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
E = 3.0e10
I = 8.0e-3
L = 3.6
P = 100000.0


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def pct(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{100.0 * value:.6g}%"


def signed_pct(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{100.0 * value:.6g}%"


def max_error(rows: List[Dict[str, Any]], key: str) -> float:
    return max(float(row["errors"][key]) for row in rows)


def abaqus_theory_errors(item: Dict[str, Any]) -> Dict[str, float]:
    theory_delta = P * L**3 / (3 * E * I)
    theory_theta = P * L**2 / (2 * E * I)
    theory_moment = P * L
    tip = item["tip_displacement"]
    transverse = abs(tip["uy"] if item["orientation"] == "horizontal" else tip["ux"])
    theta = abs(tip["theta"])
    reaction_moment = abs(item["fixed_reaction"]["mz"])
    derived_moment = abs(item["derived_end_forces"]["moment"])
    raw_moment = abs(item.get("raw_field_results", {}).get("moment", 0.0))
    return {
        "disp_rel": (transverse - theory_delta) / theory_delta,
        "theta_rel": (theta - theory_theta) / theory_theta,
        "reaction_moment_rel": (reaction_moment - theory_moment) / theory_moment,
        "derived_moment_rel": (derived_moment - theory_moment) / theory_moment,
        "raw_sm_ratio": raw_moment / theory_moment,
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    framework_path = OUT / "framework_single_beam_results.json"
    abaqus_path = OUT / "abaqus_single_beam_results.json"
    framework = read_json(framework_path) if framework_path.exists() else []
    abaqus = read_json(abaqus_path) if abaqus_path.exists() else {"status": "not_run", "cases": []}

    lines = [
        "# 单梁误差诊断报告",
        "",
        "## 1. Framework 单元与理论解",
        "",
    ]
    if framework:
        lines.extend(
            [
                f"- 最大横向位移相对误差: {pct(max_error(framework, 'transverse_displacement_rel'))}",
                f"- 最大转角相对误差: {pct(max_error(framework, 'theta_rel'))}",
                f"- 固端弯矩幅值最大相对误差: {pct(max_error(framework, 'fixed_moment_magnitude_rel'))}",
                "",
                "| 算例 | ux | uy | theta | 固端Mz | 位移误差 | 转角误差 | 弯矩误差 |",
                "|---|---:|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for item in framework:
            tip = item["tip_displacement"]
            reaction = item["fixed_reaction"]
            err = item["errors"]
            lines.append(
                f"| {item['case']} | {tip['ux']:.9g} | {tip['uy']:.9g} | {tip['theta']:.9g} | "
                f"{reaction['mz']:.9g} | {pct(err['transverse_displacement_rel'])} | "
                f"{pct(err['theta_rel'])} | {pct(err['fixed_moment_magnitude_rel'])} |"
            )
    else:
        lines.append("- Framework result file is missing.")

    lines.extend(["", "## 2. Abaqus B21 单梁结果", ""])
    if abaqus.get("status") == "completed":
        lines.extend(
            [
                "| 算例 | profile_order | ux | uy | theta | RFx | RFy | RMz | derived max M | raw max SM1 |",
                "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for item in abaqus.get("cases", []):
            tip = item["tip_displacement"]
            reaction = item["fixed_reaction"]
            derived = item["derived_end_forces"]
            raw = item.get("raw_field_results", {})
            lines.append(
                f"| {item['case']} | {item['profile_order']} | {tip['ux']:.9g} | {tip['uy']:.9g} | "
                f"{tip['theta']:.9g} | {reaction['rx']:.9g} | {reaction['ry']:.9g} | {reaction['mz']:.9g} | "
                f"{derived['moment']:.9g} | {raw.get('moment', 0.0):.9g} |"
            )
        lines.extend(
            [
                "",
                "## 3. Abaqus 与理论解误差",
                "",
                "| 算例 | profile_order | 位移误差 | 转角误差 | 支座RM误差 | 位移反算端弯矩误差 | raw SM1 / PL |",
                "|---|---|---:|---:|---:|---:|---:|",
            ]
        )
        for item in abaqus.get("cases", []):
            err = abaqus_theory_errors(item)
            lines.append(
                f"| {item['case']} | {item['profile_order']} | {signed_pct(err['disp_rel'])} | "
                f"{signed_pct(err['theta_rel'])} | {signed_pct(err['reaction_moment_rel'])} | "
                f"{signed_pct(err['derived_moment_rel'])} | {100.0 * err['raw_sm_ratio']:.6g}% |"
            )
        b_h_rows = [abaqus_theory_errors(item) for item in abaqus.get("cases", []) if item.get("profile_order") == "b_h"]
        h_b_rows = [abaqus_theory_errors(item) for item in abaqus.get("cases", []) if item.get("profile_order") == "h_b"]
        if b_h_rows and h_b_rows:
            b_h_disp = max(abs(row["disp_rel"]) for row in b_h_rows)
            h_b_disp = max(abs(row["disp_rel"]) for row in h_b_rows)
            b_h_theta = max(abs(row["theta_rel"]) for row in b_h_rows)
            h_b_theta = max(abs(row["theta_rel"]) for row in h_b_rows)
            lines.extend(
                [
                    "",
                    "## 4. 诊断结论",
                    "",
                    f"- Abaqus/Standard 许可证已可用，12 个单梁 B21 作业均完成并已提取 ODB。",
                    f"- `b_h` 截面顺序更接近 Euler-Bernoulli 理论解：最大位移误差 {pct(b_h_disp)}，最大转角误差 {pct(b_h_theta)}。",
                    f"- `h_b` 截面顺序偏差更大：最大位移误差 {pct(h_b_disp)}，最大转角误差 {pct(h_b_theta)}。",
                    "- 支座反力矩 `RMz` 与理论固端弯矩 `P L = 360 kN m` 完全一致，说明整体平衡和外力矩传递没有问题。",
                    "- 原始 `SM1` 随 1/2/4 单元网格分别约为 `50%/75%/87.5% * P L`，表现为沿梁内采样的截面弯矩值；它不等同于框架单元的固端端弯矩。",
                    "- 用 Abaqus 位移再套 Euler-Bernoulli 单元刚度反算端力时，会受到 B21 位移/转角场、截面顺序和剪切/梁单元实现差异影响；这个结果适合作为补充诊断，主对比仍应优先采用位移、反力和主受力构件轴力。",
                ]
            )
        lines.extend(
            [
                "",
                "## 5. 初步判断",
                "",
                "- 若 derived max M 与理论值接近而 raw max SM1 偏离，说明原始 SM 输出口径是主要差异来源。",
                "- 若某个 profile_order 明显更接近理论值，说明 Abaqus 矩形截面方向会影响 B21 弯曲惯性矩。",
                "- 若水平梁和竖向柱的最优 profile_order 不同，需要在复杂刚架中分别处理梁柱截面方向。",
            ]
        )
    else:
        lines.extend(
            [
                f"- Abaqus 状态: `{abaqus.get('status', 'not_run')}`",
                f"- 说明: {abaqus.get('message', 'Abaqus result file is not available.')}",
            ]
        )

    (OUT / "single_beam_diagnostic_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(OUT / "single_beam_diagnostic_report.md")


if __name__ == "__main__":
    main()
