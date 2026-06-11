from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.colors import Normalize, TwoSlopeNorm


ROOT = Path(__file__).resolve().parents[1]
CASE_DIR = ROOT / "case4_complex_truss"
OUT_DIR = Path(r"E:\agent\outputs\paper_figures")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def choose_font() -> None:
    plt.rcParams["font.sans-serif"] = [
        "Microsoft YaHei",
        "SimHei",
        "Arial Unicode MS",
        "DejaVu Sans",
    ]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["pdf.fonttype"] = 42
    plt.rcParams["ps.fonttype"] = 42


def member_segments(nodes: dict[int, tuple[float, float]], members: list[dict]) -> list[list[tuple[float, float]]]:
    return [[nodes[m["node1"]], nodes[m["node2"]]] for m in members]


def axial_values(results: dict, members: list[dict]) -> np.ndarray:
    element_results = results["element_results"]
    values = []
    for m in members:
        item = element_results[str(m["id"])]
        values.append(item["axial_force"] / 1000.0)
    return np.asarray(values, dtype=float)


def displacement_map(results: dict) -> dict[int, tuple[float, float]]:
    return {
        int(k): (float(v.get("ux", 0.0)), float(v.get("uy", 0.0)))
        for k, v in results["node_displacements"].items()
    }


def deformed_segments(
    nodes: dict[int, tuple[float, float]],
    members: list[dict],
    disp: dict[int, tuple[float, float]],
    scale: float,
) -> list[list[tuple[float, float]]]:
    segments = []
    for m in members:
        n1, n2 = m["node1"], m["node2"]
        x1, y1 = nodes[n1]
        x2, y2 = nodes[n2]
        u1, v1 = disp[n1]
        u2, v2 = disp[n2]
        segments.append([(x1 + scale * u1, y1 + scale * v1), (x2 + scale * u2, y2 + scale * v2)])
    return segments


def draw_axial_panel(ax, nodes, members, axial_kn, title, norm) -> LineCollection:
    segs = member_segments(nodes, members)
    widths = 1.0 + 1.6 * np.abs(axial_kn) / max(float(np.max(np.abs(axial_kn))), 1e-9)
    lc = LineCollection(segs, cmap="coolwarm", norm=norm, linewidths=widths, capstyle="round")
    lc.set_array(axial_kn)
    ax.add_collection(lc)

    xy = np.asarray(list(nodes.values()), dtype=float)
    ax.scatter(xy[:, 0], xy[:, 1], s=7, c="#1f1f1f", zorder=3)

    support_nodes = [1, 11]
    for nid in support_nodes:
        x, y = nodes[nid]
        ax.scatter([x], [y - 0.24], marker="^", s=34, c="#1f1f1f", zorder=4)

    load_nodes = range(46, 55)
    for nid in load_nodes:
        x, y = nodes[nid]
        ax.annotate(
            "",
            xy=(x, y - 0.42),
            xytext=(x, y + 0.42),
            arrowprops=dict(arrowstyle="-|>", color="#b2182b", lw=0.75, shrinkA=0, shrinkB=0),
        )
    ax.set_title(title, loc="left", fontsize=10.5, fontweight="bold", pad=4)
    ax.set_aspect("equal", adjustable="box")
    ax.autoscale()
    ax.margins(0.04)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_linewidth(0.8)
        spine.set_color("#303030")
    return lc


def draw_deformation_overlay(ax, nodes, members, fw_disp, abq_disp, scale: float) -> None:
    undeformed = member_segments(nodes, members)
    fw_def = deformed_segments(nodes, members, fw_disp, scale)
    abq_def = deformed_segments(nodes, members, abq_disp, scale)

    ax.add_collection(LineCollection(undeformed, colors="#c8c8c8", linewidths=0.75, linestyles="dashed"))
    ax.add_collection(LineCollection(abq_def, colors="#1f77b4", linewidths=1.25, alpha=0.95, label="Abaqus"))
    ax.add_collection(LineCollection(fw_def, colors="#d95f02", linewidths=1.0, alpha=0.9, label="本文框架"))

    ax.set_title(f"(c) 变形形态叠合（放大 {scale:.0f} 倍）", loc="left", fontsize=10.5, fontweight="bold", pad=4)
    ax.set_aspect("equal", adjustable="box")
    ax.autoscale()
    ax.margins(0.04)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.legend(loc="upper left", fontsize=8.2, frameon=False, ncol=3, handlelength=2.8)
    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_linewidth(0.8)
        spine.set_color("#303030")


def max_component(disp: dict[int, tuple[float, float]], idx: int) -> float:
    return max(abs(v[idx]) for v in disp.values())


def max_abs_displacement_mm(disp: dict[int, tuple[float, float]]) -> float:
    return max(math.hypot(u, v) for u, v in disp.values()) * 1000.0


def reaction_value(results: dict, node_id: int, component: str) -> float:
    return float(results["support_reactions"][str(node_id)][component])


def draw_table(ax, framework, abaqus, fw_disp, abq_disp, fw_axial, abq_axial, metrics) -> None:
    ax.axis("off")
    reaction_rows = [
        ("节点1 Rx / kN", reaction_value(framework, 1, "rx"), reaction_value(abaqus, 1, "rx")),
        ("节点1 Ry / kN", reaction_value(framework, 1, "ry"), reaction_value(abaqus, 1, "ry")),
        ("节点11 Ry / kN", reaction_value(framework, 11, "ry"), reaction_value(abaqus, 11, "ry")),
    ]
    rows = [
        [
            "最大 |U1| / m",
            f"{max_component(fw_disp, 0):.6e}",
            f"{max_component(abq_disp, 0):.6e}",
            f"{abs(max_component(fw_disp, 0) - max_component(abq_disp, 0)):.2e}",
        ],
        [
            "最大 |U2| / m",
            f"{max_component(fw_disp, 1):.6e}",
            f"{max_component(abq_disp, 1):.6e}",
            f"{abs(max_component(fw_disp, 1) - max_component(abq_disp, 1)):.2e}",
        ],
        [
            "最大 |U| / mm",
            f"{max_abs_displacement_mm(fw_disp):.4f}",
            f"{max_abs_displacement_mm(abq_disp):.4f}",
            f"{metrics['displacement_abs_max'] * 1000.0:.2e}",
        ],
        [
            "最大 |N| / kN",
            f"{np.max(np.abs(fw_axial)):.3f}",
            f"{np.max(np.abs(abq_axial)):.3f}",
            f"{metrics['element_axial_force_abs_max'] / 1000.0:.2e}",
        ],
    ]
    for label, fw_value_n, abq_value_n in reaction_rows:
        rows.append(
            [
                label,
                f"{fw_value_n / 1000.0:.6f}",
                f"{abq_value_n / 1000.0:.6f}",
                f"{abs(fw_value_n - abq_value_n):.2e} N",
            ]
        )

    table = ax.table(
        cellText=rows,
        colLabels=["指标", "本文框架", "Abaqus", "最大差值"],
        loc="center",
        cellLoc="center",
        colLoc="center",
        colWidths=[0.33, 0.23, 0.22, 0.22],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(7.7)
    table.scale(1.0, 1.18)

    for (r, c), cell in table.get_celld().items():
        cell.set_linewidth(0.55)
        cell.set_edgecolor("#2f2f2f")
        if r == 0:
            cell.set_facecolor("#244a7c")
            cell.set_text_props(color="white", weight="bold")
        else:
            cell.set_facecolor("#f6f8fb" if r % 2 == 0 else "white")
    ax.set_title("(d) 关键响应数值对比", loc="left", fontsize=10.5, fontweight="bold", pad=6)


def main() -> None:
    choose_font()

    model = load_json(CASE_DIR / "completed_model.json")
    framework = load_json(CASE_DIR / "framework_results.json")
    abaqus = load_json(CASE_DIR / "abaqus_results.json")
    metrics = load_json(CASE_DIR / "comparison_metrics.json")

    nodes = {int(n["id"]): (float(n["x"]), float(n["y"])) for n in model["nodes"]}
    members = sorted(model["members"], key=lambda item: item["id"])
    fw_axial = axial_values(framework, members)
    abq_axial = axial_values(abaqus, members)
    fw_disp = displacement_map(framework)
    abq_disp = displacement_map(abaqus)

    axial_limit = float(max(np.max(np.abs(fw_axial)), np.max(np.abs(abq_axial))))
    axial_norm = TwoSlopeNorm(vmin=-axial_limit, vcenter=0.0, vmax=axial_limit)

    fig = plt.figure(figsize=(12.0, 7.2))
    fig.text(
        0.5,
        0.965,
        "复杂桁架算例：本文框架与 Abaqus 独立计算结果对比",
        ha="center",
        va="top",
        fontsize=13.0,
        fontweight="bold",
    )

    ax1 = fig.add_axes([0.055, 0.645, 0.415, 0.255])
    ax2 = fig.add_axes([0.535, 0.645, 0.415, 0.255])
    ax3 = fig.add_axes([0.055, 0.085, 0.415, 0.365])
    ax4 = fig.add_axes([0.535, 0.085, 0.415, 0.365])

    lc1 = draw_axial_panel(ax1, nodes, members, fw_axial, "(a) 本文框架轴力分布", axial_norm)
    lc2 = draw_axial_panel(ax2, nodes, members, abq_axial, "(b) Abaqus 轴力分布", axial_norm)
    draw_deformation_overlay(ax3, nodes, members, fw_disp, abq_disp, scale=120.0)
    draw_table(ax4, framework, abaqus, fw_disp, abq_disp, fw_axial, abq_axial, metrics)

    cax = fig.add_axes([0.305, 0.575, 0.39, 0.026])
    cbar1 = fig.colorbar(lc1, cax=cax, orientation="horizontal")
    cbar1.set_label("轴力 N / kN（正值为受拉，负值为受压）", fontsize=9)
    cbar1.ax.tick_params(labelsize=8)

    stem = OUT_DIR / "complex_truss_result_comparison"
    fig.savefig(stem.with_suffix(".png"), dpi=600, bbox_inches="tight", facecolor="white")
    fig.savefig(stem.with_suffix(".pdf"), bbox_inches="tight", facecolor="white")
    fig.savefig(stem.with_suffix(".svg"), bbox_inches="tight", facecolor="white")
    plt.close(fig)

    print(stem.with_suffix(".png"))
    print(stem.with_suffix(".pdf"))
    print(stem.with_suffix(".svg"))


if __name__ == "__main__":
    main()
