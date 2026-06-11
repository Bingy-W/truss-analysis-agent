from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import TwoSlopeNorm
from PIL import Image
import fitz

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from create_refined_frame_result_figure import (  # noqa: E402
    CASE_DIR,
    OUT_DIR,
    axial_values,
    choose_font,
    displacement_map,
    draw_abaqus_screenshot_panel,
    draw_axial_panel,
    draw_displacement_parity_panel,
    load_json,
    muted_coolwarm,
    node_dict,
)


ROOT = Path(r"E:\agent")
REPORT_DIR = ROOT / "outputs" / "analysis_case11_complex_frame_report"
REPORT_PDF = REPORT_DIR / "report.pdf"


def render_pdf_page(doc: fitz.Document, page_idx: int, crop: tuple[float, float, float, float], zoom: float = 1.7) -> Image.Image:
    pix = doc[page_idx].get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    w, h = image.size
    x1, y1, x2, y2 = crop
    return image.crop((int(w * x1), int(h * y1), int(w * x2), int(h * y2)))


def make_report_panel() -> np.ndarray:
    with fitz.open(str(REPORT_PDF)) as doc:
        page = render_pdf_page(doc, 5, (0.075, 0.060, 0.930, 0.760), zoom=2.5)
    return np.asarray(page)


def set_panel_label(ax, label: str) -> None:
    ax.set_title(label, loc="left", fontsize=8.2, fontweight="bold", pad=2.0)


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

    fig = plt.figure(figsize=(8.2, 8.8))
    left_x = 0.065
    panel_h = 0.255
    panel_w = panel_h * 8.8 / 8.2
    ax_axial = fig.add_axes([left_x, 0.695, panel_w, panel_h])
    cax = fig.add_axes([left_x + panel_w + 0.020, 0.742, 0.014, 0.160])
    ax_disp = fig.add_axes([left_x, 0.385, panel_w, panel_h])
    ax_abaqus = fig.add_axes([left_x, 0.075, panel_w, panel_h])
    ax_report = fig.add_axes([0.430, 0.075, 0.525, 0.875])

    lc = draw_axial_panel(ax_axial, nodes, members, fw_axial, norm, cmap)
    set_panel_label(ax_axial, "(a)")
    ax_axial.set_aspect("auto")
    draw_displacement_parity_panel(ax_disp, fw_disp, abq_disp, metrics)
    set_panel_label(ax_disp, "(b)")
    ax_disp.set_aspect("equal", adjustable="box")
    draw_abaqus_screenshot_panel(ax_abaqus)
    set_panel_label(ax_abaqus, "(c)")

    report_panel = make_report_panel()
    ax_report.imshow(report_panel, aspect="auto")
    ax_report.set_title("(d)", loc="left", fontsize=8.2, fontweight="bold", pad=2.0)
    ax_report.set_xticks([])
    ax_report.set_yticks([])
    for spine in ax_report.spines.values():
        spine.set_color("#4B4B4B")
        spine.set_linewidth(0.55)

    colorbar = fig.colorbar(lc, cax=cax, orientation="vertical")
    colorbar.set_label("N / kN", fontsize=6.3, labelpad=2)
    colorbar.ax.tick_params(labelsize=6.0, length=2.0, width=0.5)
    colorbar.outline.set_linewidth(0.5)

    stem = OUT_DIR / "complex_frame_result_report_layout"
    fig.savefig(stem.with_suffix(".png"), dpi=600, bbox_inches="tight", pad_inches=0.02, facecolor="white")
    fig.savefig(stem.with_suffix(".pdf"), bbox_inches="tight", pad_inches=0.02, facecolor="white")
    fig.savefig(stem.with_suffix(".svg"), bbox_inches="tight", pad_inches=0.02, facecolor="white")
    plt.close(fig)

    print(stem.with_suffix(".png"))
    print(stem.with_suffix(".pdf"))
    print(stem.with_suffix(".svg"))


if __name__ == "__main__":
    main()
