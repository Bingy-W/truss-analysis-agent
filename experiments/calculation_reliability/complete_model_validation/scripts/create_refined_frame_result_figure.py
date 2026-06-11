from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import matplotlib.image as mpimg
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle


ROOT = Path(__file__).resolve().parents[1]
CASE_DIR = ROOT / "case11_complex_frame"
OUT_DIR = Path(r"E:\agent\outputs\paper_figures")
OUT_DIR.mkdir(parents=True, exist_ok=True)
ABAQUS_SCREENSHOT = OUT_DIR / "abaqus_frame_viewport.png"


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
    return [[nodes[int(m["node1"])], nodes[int(m["node2"])]] for m in members]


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


def set_frame_limits(ax, nodes, xpad: float = 1.4, ypad_bottom: float = 1.2, ypad_top: float = 1.2) -> None:
    xy = np.asarray(list(nodes.values()), dtype=float)
    ax.set_xlim(float(xy[:, 0].min()) - xpad, float(xy[:, 0].max()) + xpad)
    ax.set_ylim(float(xy[:, 1].min()) - ypad_bottom, float(xy[:, 1].max()) + ypad_top)


def clean_panel(ax, label: str) -> None:
    ax.set_title(label, loc="left", fontsize=7.6, fontweight="bold", pad=2.0)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_color("#4B4B4B")
        spine.set_linewidth(0.55)


def draw_fixed_support(ax, x: float, y: float) -> None:
    ax.plot([x - 0.36, x + 0.36], [y - 0.34, y - 0.34], color=DARK, lw=0.75, zorder=4)
    for offset in np.linspace(-0.30, 0.30, 5):
        ax.plot([x + offset - 0.08, x + offset + 0.02], [y - 0.52, y - 0.34], color=DARK, lw=0.55, zorder=4)


def draw_model_panel(ax, nodes, members, loads, supports) -> None:
    ax.add_collection(LineCollection(member_segments(nodes, members), colors="#4A4A4A", linewidths=0.58))
    xy = np.asarray(list(nodes.values()), dtype=float)
    ax.scatter(xy[:, 0], xy[:, 1], s=5.2, c=DARK, zorder=3)

    for support in supports:
        x, y = nodes[int(support["node_id"])]
        draw_fixed_support(ax, x, y)

    max_fx = max(abs(float(load.get("fx", 0.0))) for load in loads)
    for load in loads:
        nid = int(load["node_id"])
        x, y = nodes[nid]
        fx = float(load.get("fx", 0.0))
        fy = float(load.get("fy", 0.0))
        if fy:
            ax.annotate(
                "",
                xy=(x, y + 0.12 if fy < 0 else y + 0.75),
                xytext=(x, y + 0.75 if fy < 0 else y + 0.12),
                arrowprops=dict(arrowstyle="-|>", lw=0.65, color=RED, shrinkA=0, shrinkB=0),
                clip_on=False,
                zorder=5,
            )
        if fx:
            length = 0.34 + 0.50 * abs(fx) / max(max_fx, 1.0)
            ax.annotate(
                "",
                xy=(x - 0.08, y + 0.34),
                xytext=(x - length - 0.10, y + 0.34),
                arrowprops=dict(arrowstyle="-|>", lw=0.62, color=BLUE, shrinkA=0, shrinkB=0),
                clip_on=False,
                zorder=5,
            )

    clean_panel(ax, "(a)")
    set_frame_limits(ax, nodes, xpad=1.05, ypad_bottom=0.95, ypad_top=1.25)
    ax.legend(
        handles=[
            Line2D([0], [0], color=BLUE, lw=0.9, label="水平荷载"),
            Line2D([0], [0], color=RED, lw=0.9, label="竖向荷载"),
            Line2D([0], [0], color=DARK, lw=1.0, label="固结支座"),
        ],
        loc="lower left",
        bbox_to_anchor=(0.015, 0.020),
        fontsize=4.7,
        ncol=3,
        frameon=True,
        framealpha=0.78,
        borderpad=0.18,
        handlelength=1.25,
        handletextpad=0.25,
        columnspacing=0.45,
    )


def draw_axial_panel(ax, nodes, members, axial_kn, norm, cmap) -> LineCollection:
    max_abs = max(float(np.max(np.abs(axial_kn))), 1e-9)
    widths = 0.52 + 1.20 * np.abs(axial_kn) / max_abs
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
    ax.scatter(xy[:, 0], xy[:, 1], s=4.6, c="#222222", zorder=3)
    clean_panel(ax, "(b)")
    set_frame_limits(ax, nodes, xpad=1.05, ypad_bottom=0.55, ypad_top=0.80)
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


def draw_abaqus_screenshot_panel(ax) -> None:
    ax.set_title("(d)", loc="left", fontsize=7.6, fontweight="bold", pad=2.0)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_color("#4B4B4B")
        spine.set_linewidth(0.55)

    if not ABAQUS_SCREENSHOT.exists():
        ax.text(0.5, 0.5, "Abaqus screenshot not found", transform=ax.transAxes, fontsize=7, ha="center", va="center", color=MID)
        return

    image = mpimg.imread(ABAQUS_SCREENSHOT)
    h, w = image.shape[:2]
    image = image[int(0.01 * h) : int(0.94 * h), 0:w]
    ax.imshow(image, aspect="auto", extent=[0, 1, 0, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)


def stress_summary() -> tuple[float, float]:
    path = CASE_DIR / "abaqus_true_stress_strain.csv"
    if not path.exists():
        return math.nan, math.nan
    with path.open(encoding="utf-8-sig") as f:
        rows = [row for row in csv.DictReader(f) if row["field"] == "S"]
    max_tension = max(float(row["c1"]) for row in rows) / 1e6
    max_compression = min(float(row["c1"]) for row in rows) / 1e6
    return max_tension, max_compression


def add_micro_summary(fig, metrics) -> None:
    max_tension, max_compression = stress_summary()
    summary = (
        f"Frame validation: 45 nodes, 72 beam-column elements; "
        f"max |ΔU|={metrics['displacement_abs_max']:.2e} m, "
        f"max |ΔR|={metrics['reaction_abs_max']:.2e} N, "
        f"Smax={max_tension:.3f}/{max_compression:.3f} MPa"
    )
    fig.text(0.036, 0.020, summary, ha="left", va="bottom", fontsize=5.7, color="#333333")


def main() -> None:
    choose_font()
    model = load_json(CASE_DIR / "completed_model.json")
    framework = load_json(CASE_DIR / "framework_results.json")
    abaqus = load_json(CASE_DIR / "abaqus_results.json")
    metrics = load_json(CASE_DIR / "comparison_metrics.json")

    nodes = node_dict(model)
    members = sorted(model["members"], key=lambda item: item["id"])
    fw_axial = axial_values(framework, members)
    fw_disp = displacement_map(framework)
    abq_disp = displacement_map(abaqus)

    axial_limit = float(np.max(np.abs(fw_axial)))
    cmap = muted_coolwarm()
    norm = TwoSlopeNorm(vmin=-axial_limit, vcenter=0.0, vmax=axial_limit)

    fig = plt.figure(figsize=(7.2, 5.4))
    ax_model = fig.add_axes([0.055, 0.545, 0.400, 0.420])
    ax_axial = fig.add_axes([0.555, 0.545, 0.315, 0.420])
    cax = fig.add_axes([0.895, 0.615, 0.013, 0.285])
    ax_disp = fig.add_axes([0.055, 0.115, 0.400, 0.340])
    ax_abaqus = fig.add_axes([0.555, 0.115, 0.353, 0.340])

    draw_model_panel(ax_model, nodes, members, model["loads"], model["supports"])
    lc = draw_axial_panel(ax_axial, nodes, members, fw_axial, norm, cmap)
    draw_displacement_parity_panel(ax_disp, fw_disp, abq_disp, metrics)
    draw_abaqus_screenshot_panel(ax_abaqus)
    add_micro_summary(fig, metrics)

    colorbar = fig.colorbar(lc, cax=cax, orientation="vertical")
    colorbar.set_label("N / kN", fontsize=6.3, labelpad=2)
    colorbar.ax.tick_params(labelsize=6.2, length=2.2, width=0.5)
    colorbar.outline.set_linewidth(0.5)

    stem = OUT_DIR / "complex_frame_result_comparison_refined"
    fig.savefig(stem.with_suffix(".png"), dpi=600, bbox_inches="tight", pad_inches=0.02, facecolor="white")
    fig.savefig(stem.with_suffix(".pdf"), bbox_inches="tight", pad_inches=0.02, facecolor="white")
    fig.savefig(stem.with_suffix(".svg"), bbox_inches="tight", pad_inches=0.02, facecolor="white")
    plt.close(fig)

    print(stem.with_suffix(".png"))
    print(stem.with_suffix(".pdf"))
    print(stem.with_suffix(".svg"))


if __name__ == "__main__":
    main()
