from __future__ import annotations

import sys
from pathlib import Path

import fitz
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.colors import Normalize
from matplotlib.ticker import MaxNLocator
from PIL import Image, ImageDraw, ImageOps

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from create_refined_paper_result_figure import (  # noqa: E402
    CASE_DIR,
    OUT_DIR,
    choose_font,
    displacement_map,
    load_json,
    member_segments,
    node_dict,
)


ROOT = Path(r"E:\agent")
REPORT_PDF = ROOT / "outputs" / "analysis_20260519_174923" / "report.pdf"
ABAQUS_SCREENSHOT = ROOT / "outputs" / "paper_figures" / "abaqus_truss_deformed_no_legend.png"

BLUE = "#4C78A8"
ORANGE = "#D55E00"
DARK = "#202020"
MID = "#666666"


def render_pdf_crop(doc: fitz.Document, page_idx: int, crop: tuple[float, float, float, float], zoom: float = 2.4) -> Image.Image:
    pix = doc[page_idx].get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    w, h = image.size
    x1, y1, x2, y2 = crop
    return image.crop((int(w * x1), int(h * y1), int(w * x2), int(h * y2)))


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


def make_report_collage() -> np.ndarray:
    with fitz.open(str(REPORT_PDF)) as doc:
        input_excerpt = trim_white(render_pdf_crop(doc, 0, (0.075, 0.125, 0.925, 0.255), zoom=3.8), pad=6)
        force = trim_white(render_pdf_crop(doc, 4, (0.08, 0.205, 0.92, 0.565), zoom=3.0), pad=4)
        result_summary = trim_white(render_pdf_crop(doc, 4, (0.08, 0.095, 0.92, 0.200), zoom=3.5), pad=8)
        validation = trim_white(render_pdf_crop(doc, 4, (0.08, 0.665, 0.92, 0.765), zoom=3.5), pad=10)
        validation2 = trim_white(render_pdf_crop(doc, 4, (0.08, 0.815, 0.92, 0.900), zoom=3.5), pad=10)

    width, height = 1120, 1640
    canvas = Image.new("RGB", (width, height), "white")
    blocks = [
        (input_excerpt, 295),
        (force, 500),
        (result_summary, 210),
        (validation, 210),
        (validation2, 210),
    ]
    y = 24
    for image, box_h in blocks:
        thumb = ImageOps.contain(image, (width - 36, box_h), method=Image.Resampling.LANCZOS)
        x = (width - thumb.width) // 2
        canvas.paste(thumb, (x, y))
        y += box_h + 34

    return np.asarray(canvas)


def make_abaqus_screenshot_panel() -> np.ndarray:
    image = Image.open(ABAQUS_SCREENSHOT).convert("RGB")
    crop = trim_white(image, pad=16)
    canvas = Image.new("RGB", (1127, 430), "white")
    thumb = ImageOps.contain(crop, canvas.size, method=Image.Resampling.LANCZOS)
    canvas.paste(thumb, ((canvas.width - thumb.width) // 2, (canvas.height - thumb.height) // 2))
    return np.asarray(canvas)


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
    xpad = 0.04 * (arr[:, 0].max() - arr[:, 0].min())
    ypad = 0.10 * (arr[:, 1].max() - arr[:, 1].min())
    return arr[:, 0].min() - xpad, arr[:, 0].max() + xpad, arr[:, 1].min() - ypad, arr[:, 1].max() + ypad


def draw_deformation_panel(ax, nodes, members, disp, scale, norm, cmap, label: str | None, limits):
    segments, values = deformed_member_segments(nodes, members, disp, scale)
    lc = LineCollection(segments, cmap=cmap, norm=norm, linewidths=1.08, capstyle="round")
    lc.set_array(values)
    ax.add_collection(lc)
    deformed_xy = np.asarray(
        [(x + scale * disp[nid][0], y + scale * disp[nid][1]) for nid, (x, y) in nodes.items()],
        dtype=float,
    )
    ax.scatter(deformed_xy[:, 0], deformed_xy[:, 1], s=7.2, c="#222222", zorder=3)
    if label:
        ax.text(0.5, 1.040, label, transform=ax.transAxes, fontsize=12.0, ha="center", va="bottom", color=DARK, clip_on=False)
    ax.set_xlim(limits[0], limits[1])
    ax.set_ylim(limits[2], limits[3])
    ax.set_aspect("equal", adjustable="box")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    return lc


def draw_abaqus_screenshot(ax, label: str) -> None:
    ax.imshow(make_abaqus_screenshot_panel(), aspect="auto")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)


def draw_parity(ax, ref_mm: np.ndarray, agent_mm: np.ndarray, color: str, marker: str, legend_label: str) -> None:
    lo = float(min(ref_mm.min(), agent_mm.min()))
    hi = float(max(ref_mm.max(), agent_mm.max()))
    pad = 0.10 * max(hi - lo, 1e-9)
    lo -= pad
    hi += pad
    ax.plot([lo, hi], [lo, hi], color="#777777", lw=1.15, ls="--", zorder=1)
    ax.scatter(ref_mm, agent_mm, s=24, c=color, marker=marker, edgecolors="white", linewidths=0.35, alpha=0.88, label=legend_label, zorder=2)
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("参考解 / mm", fontsize=10.0, labelpad=3)
    ax.set_ylabel("智能体数值解 / mm", fontsize=10.0, labelpad=3)
    ax.tick_params(axis="both", labelsize=9.0, length=3.0, width=0.7, pad=2.0)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=5))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
    ax.legend(
        loc="upper left",
        bbox_to_anchor=(0.02, 1.02),
        fontsize=8.2,
        frameon=True,
        framealpha=0.88,
        facecolor="white",
        edgecolor="none",
        handlelength=1.3,
        borderaxespad=0.0,
        labelspacing=0.35,
    )
    ax.grid(False)
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    for side in ["bottom", "left"]:
        ax.spines[side].set_linewidth(0.80)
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
    deformation_scale = 210.0
    limits = combined_deformed_limits(nodes, [fw_disp, abq_disp], deformation_scale)

    node_ids = sorted(fw_disp)
    fw_ux = np.asarray([fw_disp[nid][0] for nid in node_ids], dtype=float) * 1000.0
    fw_uy = np.asarray([fw_disp[nid][1] for nid in node_ids], dtype=float) * 1000.0
    abq_ux = np.asarray([abq_disp[nid][0] for nid in node_ids], dtype=float) * 1000.0
    abq_uy = np.asarray([abq_disp[nid][1] for nid in node_ids], dtype=float) * 1000.0

    fig = plt.figure(figsize=(9.4, 6.15))

    ax_a1 = fig.add_axes([0.040, 0.705, 0.394, 0.215])
    cax_a1 = fig.add_axes([0.451, 0.725, 0.015, 0.175])
    ax_a2 = fig.add_axes([0.040, 0.470, 0.394, 0.215])
    cax_a2 = fig.add_axes([0.451, 0.490, 0.015, 0.175])
    ax_b1 = fig.add_axes([0.040, 0.085, 0.188, 0.285])
    ax_b2 = fig.add_axes([0.292, 0.085, 0.188, 0.285])
    ax_c = fig.add_axes([0.595, 0.080, 0.360, 0.845])

    lc1 = draw_deformation_panel(ax_a1, nodes, members, fw_disp, deformation_scale, norm, cmap, "智能体数值解", limits)
    draw_abaqus_screenshot(ax_a2, "Abaqus参考解")
    ax_a2.text(0.5, 0.975, "参考解", transform=ax_a2.transAxes, fontsize=12.0, ha="center", va="bottom", color=DARK, clip_on=False)
    fig.text(0.004, 0.943, "(a)", fontsize=14.0, fontweight="bold", ha="left", va="top")

    for cax, lc in [(cax_a1, lc1), (cax_a2, lc1)]:
        cb = fig.colorbar(lc, cax=cax, orientation="vertical")
        cb.set_ticks([0.0, vmax])
        cb.set_ticklabels(["0.0", f"{vmax * 1000.0:.1f}"])
        cb.set_label("位移幅值 / mm", fontsize=10.0, labelpad=4)
        cb.ax.tick_params(labelsize=9.5, length=2.6, width=0.55)
        cb.outline.set_linewidth(0.45)

    draw_parity(ax_b1, abq_ux, fw_ux, BLUE, "o", "水平位移")
    draw_parity(ax_b2, abq_uy, fw_uy, ORANGE, "s", "竖向位移")
    fig.text(0.004, 0.402, "(b)", fontsize=14.0, fontweight="bold", ha="left", va="top")

    report_panel = make_report_collage()
    ax_c.imshow(report_panel, aspect="auto")
    ax_c.set_xticks([])
    ax_c.set_yticks([])
    for spine in ax_c.spines.values():
        spine.set_visible(False)
    ax_c.set_title("(c)", loc="left", fontsize=14.0, fontweight="bold", pad=10, x=-0.095)

    stem = OUT_DIR / "complex_truss_result_five_panel"
    fig.savefig(stem.with_suffix(".png"), dpi=600, bbox_inches="tight", pad_inches=0.02, facecolor="white")
    fig.savefig(stem.with_suffix(".pdf"), bbox_inches="tight", pad_inches=0.02, facecolor="white")
    fig.savefig(stem.with_suffix(".svg"), bbox_inches="tight", pad_inches=0.02, facecolor="white")
    plt.close(fig)

    print(stem.with_suffix(".png"))
    print(stem.with_suffix(".pdf"))
    print(stem.with_suffix(".svg"))


if __name__ == "__main__":
    main()
