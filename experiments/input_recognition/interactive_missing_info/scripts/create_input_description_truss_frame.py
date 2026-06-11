from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from create_input_validation_eight_panel import (  # noqa: E402
    FRAME_DIR,
    OUT_DIR,
    TRUSS_DIR,
    choose_font,
    draw_frame_load_missing,
    draw_frame_section_missing,
    draw_frame_structure,
    draw_frame_support_missing,
    draw_truss_structure,
    draw_truss_topology_missing,
    load_json,
    save_figure,
)


def draw_truss_coordinate_axes(ax, model: dict) -> None:
    nodes = {int(node["id"]): (float(node["x"]), float(node["y"])) for node in model["nodes"]}
    y_origin = nodes[45]
    x_origin = nodes[11]
    ax.set_xlim(ax.get_xlim()[0], max(ax.get_xlim()[1], x_origin[0] + 2.95))
    ax.set_ylim(ax.get_ylim()[0], max(ax.get_ylim()[1], y_origin[1] + 2.15))
    axis_style = "-|>,head_length=0.55,head_width=0.34"
    axis_lw = 1.55

    ax.annotate(
        "",
        xy=(y_origin[0], y_origin[1] + 1.55),
        xytext=y_origin,
        arrowprops=dict(
            arrowstyle=axis_style,
            color="black",
            lw=axis_lw,
            shrinkA=0,
            shrinkB=0,
            mutation_scale=9.0,
        ),
        annotation_clip=False,
        clip_on=False,
        zorder=9,
    )
    ax.text(
        y_origin[0],
        y_origin[1] + 1.82,
        r"$y$",
        fontsize=15.5,
        ha="center",
        va="bottom",
        color="black",
        clip_on=False,
        zorder=10,
    )

    ax.annotate(
        "",
        xy=(x_origin[0] + 2.05, x_origin[1]),
        xytext=x_origin,
        arrowprops=dict(
            arrowstyle=axis_style,
            color="black",
            lw=axis_lw,
            shrinkA=0,
            shrinkB=0,
            mutation_scale=9.0,
        ),
        annotation_clip=False,
        clip_on=False,
        zorder=9,
    )
    ax.text(
        x_origin[0] + 2.32,
        x_origin[1],
        r"$x$",
        fontsize=15.5,
        ha="left",
        va="center",
        color="black",
        clip_on=False,
        zorder=10,
    )


def draw_frame_coordinate_axes(ax, model: dict) -> None:
    nodes = {int(node["id"]): (float(node["x"]), float(node["y"])) for node in model["nodes"]}
    y_origin = nodes[41]
    x_origin = nodes[5]
    ax.set_xlim(ax.get_xlim()[0], max(ax.get_xlim()[1], x_origin[0] + 2.9))
    ax.set_ylim(ax.get_ylim()[0], max(ax.get_ylim()[1], y_origin[1] + 3.2))
    axis_style = "-|>,head_length=0.55,head_width=0.34"
    axis_lw = 1.55

    ax.annotate(
        "",
        xy=(y_origin[0], y_origin[1] + 2.35),
        xytext=y_origin,
        arrowprops=dict(
            arrowstyle=axis_style,
            color="black",
            lw=axis_lw,
            shrinkA=0,
            shrinkB=0,
            mutation_scale=9.0,
        ),
        annotation_clip=False,
        clip_on=False,
        zorder=9,
    )
    ax.text(
        y_origin[0],
        y_origin[1] + 2.72,
        r"$y$",
        fontsize=15.5,
        ha="center",
        va="bottom",
        color="black",
        clip_on=False,
        zorder=10,
    )

    ax.annotate(
        "",
        xy=(x_origin[0] + 2.05, x_origin[1]),
        xytext=x_origin,
        arrowprops=dict(
            arrowstyle=axis_style,
            color="black",
            lw=axis_lw,
            shrinkA=0,
            shrinkB=0,
            mutation_scale=9.0,
        ),
        annotation_clip=False,
        clip_on=False,
        zorder=9,
    )
    ax.text(
        x_origin[0] + 2.32,
        x_origin[1],
        r"$x$",
        fontsize=15.5,
        ha="left",
        va="center",
        color="black",
        clip_on=False,
        zorder=10,
    )


def remove_panel_frame(ax, title: str) -> None:
    ax.set_title("", loc="left")
    ax.set_title("", loc="right")
    ax.set_title(title, loc="center", fontsize=13.0, fontweight="bold", pad=5.0)
    ax.set_facecolor("white")
    for spine in ax.spines.values():
        spine.set_visible(False)


def add_group_label(ax, label: str, x: float = -0.072) -> None:
    ax.text(
        x,
        1.075,
        label,
        transform=ax.transAxes,
        fontsize=14.0,
        fontweight="bold",
        ha="left",
        va="top",
        color="black",
        clip_on=False,
    )


def main() -> None:
    choose_font()
    truss_model = load_json(TRUSS_DIR / "ground_truth.json")
    frame_model = load_json(FRAME_DIR / "ground_truth.json")

    fig = plt.figure(figsize=(10.2, 5.25))
    gs = fig.add_gridspec(
        2,
        8,
        left=0.045,
        right=0.985,
        top=0.925,
        bottom=0.055,
        wspace=0.24,
        hspace=0.24,
        height_ratios=[0.78, 1.12],
    )

    ax_truss_complete = fig.add_subplot(gs[0, 0:4])
    ax_truss_topology = fig.add_subplot(gs[0, 4:8])
    ax_frame_complete = fig.add_subplot(gs[1, 0:2])
    ax_frame_support = fig.add_subplot(gs[1, 2:4])
    ax_frame_section = fig.add_subplot(gs[1, 4:6])
    ax_frame_load = fig.add_subplot(gs[1, 6:8])

    draw_truss_structure(ax_truss_complete, truss_model, "平面桁架结构", complete=True)
    remove_panel_frame(ax_truss_complete, "平面桁架结构")
    draw_truss_coordinate_axes(ax_truss_complete, truss_model)
    add_group_label(ax_truss_complete, "(a)")

    draw_truss_topology_missing(ax_truss_topology, truss_model, "缺失部分杆件描述")
    remove_panel_frame(ax_truss_topology, "缺失部分杆件描述")

    draw_frame_structure(ax_frame_complete, frame_model, "平面刚架结构", complete=True)
    remove_panel_frame(ax_frame_complete, "平面刚架结构")
    draw_frame_coordinate_axes(ax_frame_complete, frame_model)
    add_group_label(ax_frame_complete, "(b)", x=-0.15)

    draw_frame_support_missing(ax_frame_support, frame_model, "缺失支座信息描述")
    remove_panel_frame(ax_frame_support, "缺失支座信息描述")

    draw_frame_section_missing(ax_frame_section, frame_model, "缺失截面信息描述")
    remove_panel_frame(ax_frame_section, "缺失截面信息描述")

    draw_frame_load_missing(ax_frame_load, frame_model, "缺失载荷信息描述")
    remove_panel_frame(ax_frame_load, "缺失载荷信息描述")

    outputs = save_figure(fig, OUT_DIR / "input_description_truss_frame")
    for output in outputs:
        print(output)


if __name__ == "__main__":
    main()
