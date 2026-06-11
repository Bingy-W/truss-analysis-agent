from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.colors import Normalize
from matplotlib.ticker import MaxNLocator
from PIL import Image, ImageOps

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from create_refined_frame_result_figure import (  # noqa: E402
    CASE_DIR,
    OUT_DIR,
    BLUE,
    DARK,
    ORANGE,
    choose_font,
    displacement_map,
    load_json,
    node_dict,
)


FRAME_STEM = OUT_DIR / "complex_frame_result_three_panel"
ABAQUS_PANEL = OUT_DIR / "abaqus_frame_deformed_no_legend.png"


def node_displacement_magnitude(disp: dict[int, tuple[float, float]]) -> dict[int, float]:
    return {nid: float(np.hypot(uv[0], uv[1])) for nid, uv in disp.items()}


def deformed_member_segments(nodes, members, disp, scale: float):
    segments = []
    values = []
    mag = node_displacement_magnitude(disp)
    for member in members:
        n1 = int(member["node1"])
        n2 = int(member["node2"])
        x1, y1 = nodes[n1]
        x2, y2 = nodes[n2]
        u1, v1 = disp[n1]
        u2, v2 = disp[n2]
        segments.append([(x1 + scale * u1, y1 + scale * v1), (x2 + scale * u2, y2 + scale * v2)])
        values.append((mag[n1] + mag[n2]) / 2.0)
    return segments, np.asarray(values, dtype=float)


def combined_deformed_limits(nodes, disps, scale: float) -> tuple[float, float, float, float]:
    points = []
    for disp in disps:
        for nid, (x, y) in nodes.items():
            u, v = disp[nid]
            points.append((x + scale * u, y + scale * v))
    arr = np.asarray(points, dtype=float)
    width = float(arr[:, 0].max() - arr[:, 0].min())
    height = float(arr[:, 1].max() - arr[:, 1].min())
    pad = 0.06 * max(width, height)
    return (
        float(arr[:, 0].min()) - pad,
        float(arr[:, 0].max()) + pad,
        float(arr[:, 1].min()) - pad,
        float(arr[:, 1].max()) + pad,
    )


def clean_structure_axis(ax, title: str, limits) -> None:
    ax.set_title(title, loc="center", fontsize=12.0, pad=4, color=DARK)
    ax.set_xlim(limits[0], limits[1])
    ax.set_ylim(limits[2], limits[3])
    ax.set_aspect("equal", adjustable="box")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)


def draw_deformation_panel(ax, nodes, members, disp, scale, norm, cmap, title: str, limits):
    segments, values = deformed_member_segments(nodes, members, disp, scale)
    lc = LineCollection(segments, cmap=cmap, norm=norm, linewidths=1.05, capstyle="round")
    lc.set_array(values)
    ax.add_collection(lc)

    deformed_xy = np.asarray(
        [(x + scale * disp[nid][0], y + scale * disp[nid][1]) for nid, (x, y) in nodes.items()],
        dtype=float,
    )
    ax.scatter(deformed_xy[:, 0], deformed_xy[:, 1], s=6.0, c="#222222", zorder=3)
    clean_structure_axis(ax, title, limits)
    return lc


def add_colorbar(fig, lc, cax) -> None:
    cb = fig.colorbar(lc, cax=cax, orientation="vertical")
    vmax = float(lc.norm.vmax)
    cb.set_ticks([0.0, vmax])
    cb.set_ticklabels(["0.0", f"{vmax * 1000.0:.1f}"])
    cb.set_label("位移幅值 / mm", fontsize=10.0, labelpad=4)
    cb.ax.tick_params(labelsize=9.5, length=2.6, width=0.55)
    cb.outline.set_linewidth(0.45)


def trim_white(image: Image.Image, pad: int = 10) -> Image.Image:
    gray = image.convert("L")
    arr = np.asarray(gray)
    mask = arr < 248
    if not mask.any():
        return image
    ys, xs = np.where(mask)
    x1 = max(int(xs.min()) - pad, 0)
    y1 = max(int(ys.min()) - pad, 0)
    x2 = min(int(xs.max()) + pad, image.width - 1)
    y2 = min(int(ys.max()) + pad, image.height - 1)
    return image.crop((x1, y1, x2 + 1, y2 + 1))


def make_real_abaqus_no_legend() -> np.ndarray:
    image = Image.open(ABAQUS_PANEL).convert("RGB")
    crop = trim_white(image, pad=6)
    canvas = Image.new("RGB", (1000, 1000), "white")
    thumb = ImageOps.contain(crop, (980, 980), method=Image.Resampling.LANCZOS)
    canvas.paste(thumb, ((canvas.width - thumb.width) // 2, (canvas.height - thumb.height) // 2))
    return np.asarray(canvas)


def draw_real_abaqus_panel(ax, title: str) -> None:
    ax.imshow(make_real_abaqus_no_legend(), aspect="auto")
    ax.set_title(title, loc="center", fontsize=12.0, pad=4, color=DARK)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)


def parity_limits(ref_mm: np.ndarray, agent_mm: np.ndarray) -> tuple[float, float]:
    lo = float(min(ref_mm.min(), agent_mm.min()))
    hi = float(max(ref_mm.max(), agent_mm.max()))
    span = max(hi - lo, 1e-9)
    pad = 0.10 * span
    lo -= pad
    hi += pad
    if lo < 0 < hi and hi <= 0.15 * span:
        hi = 0.08 * span
    return lo, hi


def draw_parity(ax, ref_mm: np.ndarray, agent_mm: np.ndarray, color: str, marker: str, label: str) -> None:
    lo, hi = parity_limits(ref_mm, agent_mm)
    ax.plot([lo, hi], [lo, hi], color="#777777", lw=0.75, ls="--", zorder=1)
    ax.scatter(
        ref_mm,
        agent_mm,
        s=16,
        c=color,
        marker=marker,
        edgecolors="white",
        linewidths=0.25,
        alpha=0.88,
        label=label,
        zorder=2,
    )
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("参考解 / mm", fontsize=10.0, labelpad=3)
    ax.set_ylabel("智能体数值解 / mm", fontsize=10.0, labelpad=3)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=4))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4))
    ax.tick_params(axis="both", labelsize=9.0, length=3.0, width=0.7, pad=2.0)
    ax.legend(loc="upper left", fontsize=8.2, frameon=True, framealpha=0.88, facecolor="white", edgecolor="none", handlelength=1.3, borderaxespad=0.0, labelspacing=0.35)
    ax.grid(False)
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    for side in ["bottom", "left"]:
        ax.spines[side].set_linewidth(0.60)
        ax.spines[side].set_color("#333333")


def draw_merged_parity(ax, abq_ux, fw_ux, abq_uy, fw_uy) -> None:
    values = np.concatenate([abq_ux, fw_ux, abq_uy, fw_uy])
    lo = float(values.min())
    hi = float(values.max())
    pad = 0.08 * max(hi - lo, 1e-9)
    lo -= pad
    hi += pad
    ax.plot([lo, hi], [lo, hi], color="#777777", lw=0.75, ls="--", zorder=1)
    ax.scatter(
        abq_ux,
        fw_ux,
        s=17,
        c=BLUE,
        marker="o",
        edgecolors="white",
        linewidths=0.25,
        alpha=0.88,
        label="水平位移",
        zorder=2,
    )
    ax.scatter(
        abq_uy,
        fw_uy,
        s=17,
        c=ORANGE,
        marker="s",
        edgecolors="white",
        linewidths=0.25,
        alpha=0.88,
        label="竖向位移",
        zorder=2,
    )
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("参考解 / mm", fontsize=10.0, labelpad=3)
    ax.set_ylabel("智能体数值解 / mm", fontsize=10.0, labelpad=3)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=5))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
    ax.tick_params(axis="both", labelsize=9.0, length=3.0, width=0.7, pad=2.0)
    ax.legend(loc="upper left", fontsize=8.2, frameon=True, framealpha=0.88, facecolor="white", edgecolor="none", handlelength=1.3, borderaxespad=0.0, labelspacing=0.35)
    ax.grid(False)
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    for side in ["bottom", "left"]:
        ax.spines[side].set_linewidth(0.60)
        ax.spines[side].set_color("#333333")


def main() -> None:
    choose_font()
    model = load_json(CASE_DIR / "completed_model.json")
    framework = load_json(CASE_DIR / "framework_results.json")
    abaqus = load_json(CASE_DIR / "abaqus_results.json")

    nodes = node_dict(model)
    members = sorted(model["members"], key=lambda item: int(item["id"]))
    fw_disp = displacement_map(framework)
    abq_disp = displacement_map(abaqus)

    fw_mag = np.asarray(list(node_displacement_magnitude(fw_disp).values()), dtype=float)
    abq_mag = np.asarray(list(node_displacement_magnitude(abq_disp).values()), dtype=float)
    vmax = float(max(fw_mag.max(), abq_mag.max()))
    norm = Normalize(vmin=0.0, vmax=vmax)
    cmap = plt.get_cmap("jet")
    deformation_scale = 185.0
    limits = combined_deformed_limits(nodes, [fw_disp, abq_disp], deformation_scale)

    node_ids = sorted(fw_disp)
    fw_ux = np.asarray([fw_disp[nid][0] for nid in node_ids], dtype=float) * 1000.0
    fw_uy = np.asarray([fw_disp[nid][1] for nid in node_ids], dtype=float) * 1000.0
    abq_ux = np.asarray([abq_disp[nid][0] for nid in node_ids], dtype=float) * 1000.0
    abq_uy = np.asarray([abq_disp[nid][1] for nid in node_ids], dtype=float) * 1000.0

    fig = plt.figure(figsize=(8.6, 7.2))
    ax_agent = fig.add_axes([0.070, 0.555, 0.335, 0.385])
    cax_agent = fig.add_axes([0.420, 0.630, 0.014, 0.245])
    ax_abaqus = fig.add_axes([0.550, 0.555, 0.335, 0.385])
    cax_abaqus = fig.add_axes([0.900, 0.630, 0.014, 0.245])
    ax_ux = fig.add_axes([0.120, 0.095, 0.285, 0.340])
    ax_uy = fig.add_axes([0.600, 0.095, 0.285, 0.340])

    lc_agent = draw_deformation_panel(ax_agent, nodes, members, fw_disp, deformation_scale, norm, cmap, "智能体数值解", limits)
    draw_real_abaqus_panel(ax_abaqus, "参考解")
    add_colorbar(fig, lc_agent, cax_agent)
    add_colorbar(fig, lc_agent, cax_abaqus)

    draw_parity(ax_ux, abq_ux, fw_ux, BLUE, "o", "水平位移")
    draw_parity(ax_uy, abq_uy, fw_uy, ORANGE, "s", "竖向位移")

    fig.text(0.045, 0.942, "(a)", fontsize=14.0, fontweight="bold", ha="left", va="top", color=DARK)
    fig.text(0.525, 0.942, "(b)", fontsize=14.0, fontweight="bold", ha="left", va="top", color=DARK)
    fig.text(0.070, 0.455, "(c)", fontsize=14.0, fontweight="bold", ha="left", va="top", color=DARK)

    for suffix in [".png", ".pdf", ".svg"]:
        kwargs = {"bbox_inches": "tight", "pad_inches": 0.02, "facecolor": "white"}
        if suffix == ".png":
            kwargs["dpi"] = 600
        fig.savefig(FRAME_STEM.with_suffix(suffix), **kwargs)
    plt.close(fig)

    print(FRAME_STEM.with_suffix(".png"))
    print(FRAME_STEM.with_suffix(".pdf"))
    print(FRAME_STEM.with_suffix(".svg"))
    print(ABAQUS_PANEL)


if __name__ == "__main__":
    main()
