from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.image as mpimg
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon


ROOT = Path(__file__).resolve().parents[1]
CASE_DIR = ROOT / "case4_complex_truss"
ABAQUS_WORK = ROOT / "abaqus_work"
OUT_DIR = Path(r"E:\agent\outputs\paper_figures")
OUT_DIR.mkdir(parents=True, exist_ok=True)
ABAQUS_SCREENSHOT = OUT_DIR / "abaqus_truss_viewport.png"


BLUE = "#4C78A8"
ORANGE = "#D55E00"
RED = "#B2182B"
DARK = "#202020"
MID = "#696969"
LIGHT = "#D6D6D6"


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8-sig") as f:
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
    plt.rcParams["axes.linewidth"] = 0.6


def muted_coolwarm() -> LinearSegmentedColormap:
    return LinearSegmentedColormap.from_list(
        "muted_coolwarm",
        ["#4666B0", "#9DB8E8", "#F2F2F0", "#E99B7A", "#A9342D"],
        N=256,
    )


def node_dict(model: dict) -> dict[int, tuple[float, float]]:
    return {int(n["id"]): (float(n["x"]), float(n["y"])) for n in model["nodes"]}


def member_segments(nodes: dict[int, tuple[float, float]], members: list[dict]) -> list[list[tuple[float, float]]]:
    return [[nodes[m["node1"]], nodes[m["node2"]]] for m in members]


def axial_values(results: dict, members: list[dict]) -> np.ndarray:
    return np.asarray(
        [float(results["element_results"][str(m["id"])]["axial_force"]) / 1000.0 for m in members],
        dtype=float,
    )


def displacement_map(results: dict) -> dict[int, tuple[float, float]]:
    return {
        int(k): (float(v.get("ux", 0.0)), float(v.get("uy", 0.0)))
        for k, v in results["node_displacements"].items()
    }


def deformed_segments(nodes, members, disp, scale: float) -> list[list[tuple[float, float]]]:
    segments = []
    for m in members:
        n1 = m["node1"]
        n2 = m["node2"]
        x1, y1 = nodes[n1]
        x2, y2 = nodes[n2]
        u1, v1 = disp[n1]
        u2, v2 = disp[n2]
        segments.append([(x1 + scale * u1, y1 + scale * v1), (x2 + scale * u2, y2 + scale * v2)])
    return segments


def set_structure_limits(ax, nodes, xpad: float = 0.9, ypad_bottom: float = 0.65, ypad_top: float = 0.65) -> None:
    xy = np.asarray(list(nodes.values()), dtype=float)
    ax.set_xlim(float(xy[:, 0].min()) - xpad, float(xy[:, 0].max()) + xpad)
    ax.set_ylim(float(xy[:, 1].min()) - ypad_bottom, float(xy[:, 1].max()) + ypad_top)


def clean_panel(ax, title: str) -> None:
    ax.set_title(title, loc="left", fontsize=7.6, fontweight="bold", pad=2.0)
    ax.set_aspect("auto")
    ax.autoscale()
    ax.margins(0.032)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_color("#4B4B4B")
        spine.set_linewidth(0.55)


def draw_pinned_support(ax, x: float, y: float) -> None:
    triangle = Polygon(
        [(x, y - 0.06), (x - 0.28, y - 0.50), (x + 0.28, y - 0.50)],
        closed=True,
        facecolor=DARK,
        edgecolor=DARK,
        linewidth=0.6,
        zorder=4,
    )
    ax.add_patch(triangle)
    ax.plot([x - 0.36, x + 0.36], [y - 0.55, y - 0.55], color=DARK, lw=0.7, zorder=4)


def draw_roller_support(ax, x: float, y: float) -> None:
    triangle = Polygon(
        [(x, y - 0.06), (x - 0.28, y - 0.42), (x + 0.28, y - 0.42)],
        closed=True,
        facecolor="white",
        edgecolor=DARK,
        linewidth=0.75,
        zorder=4,
    )
    ax.add_patch(triangle)
    ax.scatter(
        [x - 0.13, x + 0.13],
        [y - 0.53, y - 0.53],
        s=10,
        facecolors="white",
        edgecolors=DARK,
        linewidths=0.65,
        zorder=4,
    )


def draw_model_panel(ax, nodes, members, loads) -> None:
    ax.add_collection(LineCollection(member_segments(nodes, members), colors="#4A4A4A", linewidths=0.55))
    xy = np.asarray(list(nodes.values()), dtype=float)
    ax.scatter(xy[:, 0], xy[:, 1], s=6, c=DARK, zorder=3)

    x_left, y_left = nodes[1]
    x_right, y_right = nodes[11]
    draw_pinned_support(ax, x_left, y_left)
    draw_roller_support(ax, x_right, y_right)

    for load in loads:
        nid = int(load["node_id"])
        x, y = nodes[nid]
        fx = float(load.get("fx", 0.0))
        fy = float(load.get("fy", 0.0))
        if fy:
            ax.annotate(
                "",
                xy=(x, y + 0.12 if fy < 0 else y + 0.86),
                xytext=(x, y + 0.86 if fy < 0 else y + 0.12),
                arrowprops=dict(arrowstyle="-|>", lw=0.75, color=RED, shrinkA=0, shrinkB=0),
                clip_on=False,
                zorder=5,
            )
        if fx:
            direction = 1.0 if fx > 0 else -1.0
            fx_length = 0.42 + 0.26 * min(abs(fx) / 8000.0, 1.0)
            if fx > 0:
                x_tail = x - fx_length - 0.14
                x_head = x - 0.14
            else:
                x_tail = x + fx_length + 0.14
                x_head = x + 0.14
            ax.annotate(
                "",
                xy=(x_head, y + 0.48),
                xytext=(x_tail, y + 0.48),
                arrowprops=dict(arrowstyle="-|>", lw=0.72, color=BLUE, shrinkA=0, shrinkB=0),
                clip_on=False,
                zorder=5,
            )
    clean_panel(ax, "(a)")
    set_structure_limits(ax, nodes, xpad=0.6, ypad_bottom=0.95, ypad_top=1.45)
    support_handles = [
        Line2D([0], [0], marker="^", linestyle="", color=DARK, markersize=5.0, markerfacecolor=DARK, label="铰支"),
        Line2D([0], [0], marker="o", linestyle="", color=DARK, markersize=4.2, markerfacecolor="white", label="滚支"),
    ]
    ax.legend(
        handles=support_handles,
        loc="lower left",
        bbox_to_anchor=(0.020, 0.035),
        fontsize=4.7,
        ncol=2,
        frameon=True,
        framealpha=0.78,
        borderpad=0.18,
        handletextpad=0.25,
        columnspacing=0.42,
        labelspacing=0.16,
    )


def draw_axial_panel(ax, nodes, members, axial_kn, norm, cmap) -> LineCollection:
    max_abs = max(float(np.max(np.abs(axial_kn))), 1e-9)
    widths = 0.55 + 1.15 * np.abs(axial_kn) / max_abs
    lc = LineCollection(
        member_segments(nodes, members),
        cmap=cmap,
        norm=norm,
        linewidths=widths,
        capstyle="round",
    )
    lc.set_array(axial_kn)
    ax.add_collection(lc)
    xy = np.asarray(list(nodes.values()), dtype=float)
    ax.scatter(xy[:, 0], xy[:, 1], s=4.8, c="#222222", zorder=3)
    clean_panel(ax, "(b)")
    set_structure_limits(ax, nodes, xpad=0.6, ypad_bottom=0.45, ypad_top=0.45)
    return lc


def draw_displacement_parity_panel(ax, fw_disp, abq_disp, metrics) -> None:
    node_ids = sorted(fw_disp)
    fw_ux = np.asarray([fw_disp[nid][0] for nid in node_ids], dtype=float) * 1000.0
    fw_uy = np.asarray([fw_disp[nid][1] for nid in node_ids], dtype=float) * 1000.0
    abq_ux = np.asarray([abq_disp[nid][0] for nid in node_ids], dtype=float) * 1000.0
    abq_uy = np.asarray([abq_disp[nid][1] for nid in node_ids], dtype=float) * 1000.0
    errors_m = np.asarray(
        [
            math.hypot(fw_disp[nid][0] - abq_disp[nid][0], fw_disp[nid][1] - abq_disp[nid][1])
            for nid in node_ids
        ],
        dtype=float,
    )

    values = np.concatenate([fw_ux, fw_uy, abq_ux, abq_uy])
    lo = float(values.min())
    hi = float(values.max())
    pad = 0.08 * max(hi - lo, 1e-9)
    lo -= pad
    hi += pad

    ax.plot([lo, hi], [lo, hi], color="#777777", lw=0.75, ls="--", zorder=1, label="y=x")
    ax.scatter(abq_ux, fw_ux, s=13, c=BLUE, marker="o", edgecolors="white", linewidths=0.25, alpha=0.86, label="Ux", zorder=2)
    ax.scatter(abq_uy, fw_uy, s=15, c=ORANGE, marker="s", edgecolors="white", linewidths=0.25, alpha=0.86, label="Uy", zorder=2)
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.grid(True, color="#E0E0E0", linewidth=0.45)
    ax.set_title("(c)", loc="left", fontsize=7.6, fontweight="bold", pad=2.0)
    ax.set_xlabel("Abaqus 位移 / mm", fontsize=5.8, labelpad=1.5)
    ax.set_ylabel("本文框架位移 / mm", fontsize=5.8, labelpad=1.5)
    ax.tick_params(axis="both", labelsize=5.2, length=2.2, width=0.5, pad=1.5)
    ax.legend(loc="upper left", fontsize=5.4, frameon=False, ncol=3, handlelength=1.4, columnspacing=0.8)
    for spine in ax.spines.values():
        spine.set_color("#4B4B4B")
        spine.set_linewidth(0.55)
    ax.text(
        0.965,
        0.075,
        f"max |ΔU| = {metrics['displacement_abs_max']:.2e} m\nmean |ΔU| = {errors_m.mean():.2e} m",
        transform=ax.transAxes,
        fontsize=5.3,
        ha="right",
        va="bottom",
        color=DARK,
        bbox=dict(boxstyle="round,pad=0.22", fc="white", ec="#CCCCCC", lw=0.5, alpha=0.92),
    )


def reaction_value(results: dict, node_id: int, component: str) -> float:
    return float(results["support_reactions"][str(node_id)][component])


def draw_abaqus_run_panel(ax, framework, abaqus, metrics) -> None:
    ax.set_axis_off()
    ax.set_title("(d)", loc="left", fontsize=8.1, fontweight="bold", pad=2.5)

    status = load_json(ABAQUS_WORK / "abaqus_run_status.json")
    sta_lines = (ABAQUS_WORK / "Truss_10span_4level_Analysis.sta").read_text(encoding="utf-8", errors="ignore").splitlines()
    dat_tail = (ABAQUS_WORK / "Truss_10span_4level_Analysis.dat").read_text(encoding="utf-8", errors="ignore").splitlines()[-8:]
    completion = next((line.strip() for line in sta_lines if "COMPLETED SUCCESSFULLY" in line), "")
    dat_done = next((line.strip() for line in dat_tail if "ANALYSIS COMPLETE" in line), "")

    box = plt.Rectangle((0.0, 0.43), 1.0, 0.53, transform=ax.transAxes, fc="#F7F7F7", ec="#B9B9B9", lw=0.65)
    ax.add_patch(box)
    log_text = "\n".join(
        [
            "Abaqus/Standard 2026 run record",
            "JOB  Truss_10span_4level_Analysis",
            "DATE 19-May-2026  TIME 15:43:02",
            f"ODB  {status['truss']['odb']}",
            completion,
            dat_done,
            f"license: {status['license_status']}",
        ]
    )
    ax.text(
        0.035,
        0.915,
        log_text,
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=5.6,
        family="Consolas",
        color="#262626",
        linespacing=1.28,
    )

    reaction_rows = [
        ("R1x", reaction_value(framework, 1, "rx"), reaction_value(abaqus, 1, "rx")),
        ("R1y", reaction_value(framework, 1, "ry"), reaction_value(abaqus, 1, "ry")),
        ("R11y", reaction_value(framework, 11, "ry"), reaction_value(abaqus, 11, "ry")),
    ]
    y0 = 0.30
    ax.text(0.02, y0 + 0.065, "支座反力对比（kN）", transform=ax.transAxes, fontsize=6.1, fontweight="bold", ha="left")
    for i, (label, fw_n, abq_n) in enumerate(reaction_rows):
        x = 0.02 + i * 0.32
        ax.text(x, y0, label, transform=ax.transAxes, fontsize=5.9, color=MID, ha="left")
        ax.text(x, y0 - 0.075, f"{fw_n / 1000:.3f} / {abq_n / 1000:.3f}", transform=ax.transAxes, fontsize=6.4, color=DARK, ha="left")
    ax.text(
        0.02,
        0.065,
        f"max |ΔR| = {metrics['reaction_abs_max']:.2e} N    max |ΔN| = {metrics['element_axial_force_abs_max']:.3f} N",
        transform=ax.transAxes,
        fontsize=6.0,
        ha="left",
        color=DARK,
    )
    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_color("#4B4B4B")
        spine.set_linewidth(0.55)


def draw_abaqus_screenshot_panel(ax, metrics) -> None:
    ax.set_title("(d)", loc="left", fontsize=7.6, fontweight="bold", pad=2.0)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_color("#4B4B4B")
        spine.set_linewidth(0.55)

    if ABAQUS_SCREENSHOT.exists():
        image = mpimg.imread(ABAQUS_SCREENSHOT)
        h, w = image.shape[:2]
        image = image[int(0.04 * h) : int(0.80 * h), int(0.02 * w) : int(0.985 * w)]
        ax.imshow(image, aspect="auto", extent=[0, 1, 0, 1])
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
    else:
        ax.text(
            0.5,
            0.5,
            "Abaqus/CAE screenshot not found",
            transform=ax.transAxes,
            fontsize=7,
            ha="center",
            va="center",
            color=MID,
        )


def main() -> None:
    choose_font()
    model = load_json(CASE_DIR / "completed_model.json")
    framework = load_json(CASE_DIR / "framework_results.json")
    abaqus = load_json(CASE_DIR / "abaqus_results.json")
    metrics = load_json(CASE_DIR / "comparison_metrics.json")

    nodes = node_dict(model)
    members = sorted(model["members"], key=lambda item: item["id"])
    fw_axial = axial_values(framework, members)
    abq_axial = axial_values(abaqus, members)
    fw_disp = displacement_map(framework)
    abq_disp = displacement_map(abaqus)

    axial_limit = float(max(np.max(np.abs(fw_axial)), np.max(np.abs(abq_axial))))
    cmap = muted_coolwarm()
    norm = TwoSlopeNorm(vmin=-axial_limit, vcenter=0.0, vmax=axial_limit)

    fig = plt.figure(figsize=(8.8, 3.34))
    ax_model = fig.add_axes([0.035, 0.555, 0.435, 0.390])
    ax_axial = fig.add_axes([0.535, 0.555, 0.365, 0.390])
    cax = fig.add_axes([0.914, 0.618, 0.011, 0.265])
    ax_def = fig.add_axes([0.035, 0.085, 0.435, 0.390])
    ax_run = fig.add_axes([0.535, 0.085, 0.390, 0.390])

    draw_model_panel(ax_model, nodes, members, model["loads"])
    lc = draw_axial_panel(ax_axial, nodes, members, fw_axial, norm, cmap)
    draw_displacement_parity_panel(ax_def, fw_disp, abq_disp, metrics)
    draw_abaqus_screenshot_panel(ax_run, metrics)

    colorbar = fig.colorbar(lc, cax=cax, orientation="vertical")
    colorbar.set_label("N / kN", fontsize=6.3, labelpad=2)
    colorbar.ax.tick_params(labelsize=6.2, length=2.2, width=0.5)
    colorbar.outline.set_linewidth(0.5)

    stem = OUT_DIR / "complex_truss_result_comparison_refined"
    fig.savefig(stem.with_suffix(".png"), dpi=600, bbox_inches="tight", pad_inches=0.02, facecolor="white")
    fig.savefig(stem.with_suffix(".pdf"), bbox_inches="tight", pad_inches=0.02, facecolor="white")
    fig.savefig(stem.with_suffix(".svg"), bbox_inches="tight", pad_inches=0.02, facecolor="white")
    plt.close(fig)

    print(stem.with_suffix(".png"))
    print(stem.with_suffix(".pdf"))
    print(stem.with_suffix(".svg"))


if __name__ == "__main__":
    main()
