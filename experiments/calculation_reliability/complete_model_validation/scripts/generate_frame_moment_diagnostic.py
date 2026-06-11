from __future__ import annotations

from reliability_utils import read_json, validation_root, write_csv, write_json


def main() -> None:
    root = validation_root()
    case_dir = root / "case11_complex_frame"
    framework = read_json(case_dir / "framework_results.json")
    abaqus = read_json(case_dir / "abaqus_results.json")
    model = read_json(case_dir / "completed_model.json")
    nodes = {int(node["id"]): (float(node["x"]), float(node["y"])) for node in model["nodes"]}
    members = {int(member["id"]): member for member in model.get("members") or model.get("elements") or []}
    rows = []
    ratios = []
    for element_id_text, fw in framework["element_results"].items():
        element_id = int(element_id_text)
        raw = abaqus.get("raw_field_element_results", {}).get(element_id_text, {})
        sm = float(raw.get("moment", 0.0))
        end_moment = float(fw.get("moment", 0.0))
        ratio = sm / end_moment if abs(end_moment) > 1e-12 else None
        if ratio is not None:
            ratios.append(ratio)
        member = members[element_id]
        n1 = int(member["node1"])
        n2 = int(member["node2"])
        c1 = nodes[n1]
        c2 = nodes[n2]
        rows.append(
            {
                "element_id": element_id,
                "coord": f"({c1[0]:.1f},{c1[1]:.1f})-({c2[0]:.1f},{c2[1]:.1f})",
                "framework_end_moment_max": end_moment,
                "abaqus_sm1_element_nodal_max": sm,
                "sm_to_end_moment_ratio": ratio,
                "sm_output_positions": ";".join(
                    f"{item.get('position')}@node{item.get('node_label')}"
                    for item in raw.get("sm_values", [])
                ),
            }
        )
    write_csv(
        case_dir / "frame_moment_diagnostic.csv",
        rows,
        [
            "element_id",
            "coord",
            "framework_end_moment_max",
            "abaqus_sm1_element_nodal_max",
            "sm_to_end_moment_ratio",
            "sm_output_positions",
        ],
    )
    ratio_mean = sum(ratios) / len(ratios) if ratios else None
    aligned = ratio_mean is not None and max(abs(ratio - 1.0) for ratio in ratios) < 1e-5
    if aligned:
        finding = "当前 Abaqus 输出的 SM1 与框架单元端弯矩最大值已基本一致，说明 B23 单元与 b,h 矩形截面输入顺序使参考模型与本文 Euler-Bernoulli 刚架单元口径对齐。"
        detail = "当前 ODB 中 `SM` 按 `ELEMENT_NODAL` 位置保存，且各单元 `SM1` 最大值与框架端弯矩最大值在数值精度内一致。"
        recommended_primary = "可将 Abaqus 的节点位移、支座反力、主受力构件轴力和端弯矩作为同一理论口径下的独立软件对比结果。"
        recommended_metric = "论文主表仍可优先展示 U1/U2、RF1/RF2 和主受力构件轴力；端弯矩可作为补充表或正文说明。"
    else:
        finding = "Abaqus 的 SM1 场输出与框架中的单元端弯矩 m_i/m_j 尚未形成一致口径。"
        detail = "当前 ODB 中 `SM` 已按 `ELEMENT_NODAL` 位置保存，但每个单元输出仍需结合单元类型、截面方向和输出位置判断。"
        recommended_primary = "如果需要严格比较端弯矩，应基于 Abaqus 的 U1/U2/UR3 位移结果，并采用相同梁单元刚度关系反算端弯矩。"
        recommended_metric = "论文中的主对比指标建议采用 U1/U2、RF1/RF2 和主受力构件轴力；Abaqus 原始 SM 仅作为诊断输出保留。"

    summary = {
        "status": "completed",
        "purpose": "对比 Abaqus ELEMENT_NODAL 位置的 SM1 输出与框架端弯矩定义。",
        "finding": finding,
        "detail": detail,
        "element_count": len(rows),
        "ratio_min": min(ratios) if ratios else None,
        "ratio_max": max(ratios) if ratios else None,
        "ratio_mean": ratio_mean,
        "recommended_primary_moment_comparison": recommended_primary,
        "recommended_paper_metric": recommended_metric,
    }
    write_json(case_dir / "frame_moment_diagnostic.json", summary)
    _write_markdown(case_dir / "frame_moment_diagnostic.md", summary, rows[:10])
    print(case_dir / "frame_moment_diagnostic.md")


def _write_markdown(path, summary, preview_rows):
    lines = [
        "# 刚架弯矩口径诊断",
        "",
        "本文件记录 Abaqus 梁单元 `SM/SF` 输出与框架端弯矩的数值口径检查。",
        "",
        "## 摘要",
        "",
        f"- 状态: `{summary['status']}`",
        f"- 单元数量: {summary['element_count']}",
        f"- SM 与框架端弯矩比值平均值: {summary['ratio_mean']}",
        f"- SM 与框架端弯矩比值最小值: {summary['ratio_min']}",
        f"- SM 与框架端弯矩比值最大值: {summary['ratio_max']}",
        "",
        "## 诊断结论",
        "",
        summary["finding"],
        "",
        summary["detail"],
        "",
        "## 前 10 个单元预览",
        "",
        "| 单元 | 坐标 | 框架最大端弯矩 | Abaqus SM1 最大值 | 比值 |",
        "|---:|---|---:|---:|---:|",
    ]
    for row in preview_rows:
        ratio = row["sm_to_end_moment_ratio"]
        lines.append(
            f"| {row['element_id']} | {row['coord']} | {row['framework_end_moment_max']:.6g} | {row['abaqus_sm1_element_nodal_max']:.6g} | {ratio:.6g} |"
        )
    lines.extend(
        [
            "",
            "## 建议使用方式",
            "",
            f"- {summary['recommended_primary_moment_comparison']}",
            f"- {summary['recommended_paper_metric']}",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
