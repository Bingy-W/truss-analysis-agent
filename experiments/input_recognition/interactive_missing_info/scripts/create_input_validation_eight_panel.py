from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon, Rectangle


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = Path(r"E:\agent\outputs\paper_figures")
OUT_DIR.mkdir(parents=True, exist_ok=True)

TRUSS_DIR = ROOT / "case4_complex_truss"
FRAME_DIR = ROOT / "case11_complex_frame"

DARK = "#252525"
MID = "#6F6F6F"
LIGHT = "#D8D8D8"
GRID = "#A8A8A8"
RED = "#C9362C"
BLUE = "#2F6FA3"
GREEN = "#2F7D5C"
ORANGE = "#D17C22"
PURPLE = "#7B5AA6"
PANEL_BG = "#FBFBFA"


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


def nodes_by_id(model: dict) -> dict[int, tuple[float, float]]:
    return {int(node["id"]): (float(node["x"]), float(node["y"])) for node in model["nodes"]}


def members_of(model: dict) -> list[dict]:
    return sorted(model.get("members", model.get("elements", [])), key=lambda item: int(item["id"]))


def member_segments(nodes: dict[int, tuple[float, float]], members: list[dict]) -> list[list[tuple[float, float]]]:
    return [[nodes[int(member["node1"])], nodes[int(member["node2"])]] for member in members]


def classify_members(nodes: dict[int, tuple[float, float]], members: list[dict]) -> dict[str, list[dict]]:
    groups = {"horizontal": [], "vertical": [], "diagonal": [], "beam": [], "column": []}
    for member in members:
        x1, y1 = nodes[int(member["node1"])]
        x2, y2 = nodes[int(member["node2"])]
        dx = abs(x2 - x1)
        dy = abs(y2 - y1)
        member_type = member.get("type")
        if member_type in ("beam", "column"):
            groups[member_type].append(member)
        elif dx > 1e-9 and dy > 1e-9:
            groups["diagonal"].append(member)
        elif dx >= dy:
            groups["horizontal"].append(member)
        else:
            groups["vertical"].append(member)
    return groups


def setup_panel(ax, title: str) -> None:
    ax.set_facecolor(PANEL_BG)
    ax.set_title(title, loc="left", fontsize=8.7, fontweight="bold", pad=3.0)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_linewidth(0.65)
        spine.set_color("#404040")


def set_limits(ax, nodes: dict[int, tuple[float, float]], xpad: float, ypad_bottom: float, ypad_top: float) -> None:
    xy = np.asarray(list(nodes.values()), dtype=float)
    ax.set_xlim(float(xy[:, 0].min()) - xpad, float(xy[:, 0].max()) + xpad)
    ax.set_ylim(float(xy[:, 1].min()) - ypad_bottom, float(xy[:, 1].max()) + ypad_top)


def callout(ax, text: str, xy: tuple[float, float], color: str = RED, size: float = 6.8, align: str = "left") -> None:
    ax.text(
        xy[0],
        xy[1],
        text,
        fontsize=size,
        ha=align,
        va="top",
        color=color,
        linespacing=1.22,
        bbox=dict(boxstyle="round,pad=0.24", fc="white", ec=color, lw=0.72, alpha=0.96),
        zorder=10,
    )


def draw_pinned_support(ax, x: float, y: float, color: str = DARK, size: float = 1.0) -> None:
    width = 0.56 * size
    height = 0.46 * size
    tri = Polygon(
        [(x, y - 0.07 * size), (x - width / 2, y - height), (x + width / 2, y - height)],
        closed=True,
        facecolor=color,
        edgecolor=color,
        linewidth=0.7,
        zorder=5,
    )
    ax.add_patch(tri)
    ax.plot([x - width * 0.62, x + width * 0.62], [y - height - 0.08 * size, y - height - 0.08 * size], color=color, lw=0.75, zorder=5)


def draw_roller_support(ax, x: float, y: float, color: str = DARK, size: float = 1.0) -> None:
    width = 0.56 * size
    height = 0.40 * size
    tri = Polygon(
        [(x, y - 0.07 * size), (x - width / 2, y - height), (x + width / 2, y - height)],
        closed=True,
        facecolor="white",
        edgecolor=color,
        linewidth=0.75,
        zorder=5,
    )
    ax.add_patch(tri)
    ax.scatter(
        [x - 0.13 * size, x + 0.13 * size],
        [y - height - 0.14 * size, y - height - 0.14 * size],
        s=12 * size,
        facecolors="white",
        edgecolors=color,
        linewidths=0.65,
        zorder=5,
    )


def draw_fixed_support(ax, x: float, y: float, color: str = DARK) -> None:
    ax.plot([x - 0.45, x + 0.45], [y - 0.38, y - 0.38], color=color, lw=1.0, zorder=5)
    for k in range(4):
        ax.plot([x - 0.42 + 0.24 * k, x - 0.24 + 0.24 * k], [y - 0.58, y - 0.38], color=color, lw=0.75, zorder=5)


def draw_load_arrow(ax, x: float, y: float, fx: float = 0.0, fy: float = 0.0, color: str = RED, dashed: bool = False) -> None:
    style = (0, (3, 2)) if dashed else "solid"
    arrow_style = "-|>,head_length=0.75,head_width=0.42"
    if fy:
        head_y = y - 0.34 if fy < 0 else y + 0.74
        tail_y = y + 0.72 if fy < 0 else y - 0.34
        ax.annotate(
            "",
            xy=(x, head_y),
            xytext=(x, tail_y),
            arrowprops=dict(arrowstyle=arrow_style, color=color, lw=1.18, linestyle=style, shrinkA=0, shrinkB=0),
            clip_on=False,
            zorder=6,
        )
    if fx:
        if fx > 0:
            x0, x1 = x - 0.78, x - 0.17
        else:
            x0, x1 = x + 0.78, x + 0.17
        ax.annotate(
            "",
            xy=(x1, y + 0.34),
            xytext=(x0, y + 0.34),
            arrowprops=dict(arrowstyle=arrow_style, color=BLUE, lw=1.12, linestyle=style, shrinkA=0, shrinkB=0),
            clip_on=False,
            zorder=6,
        )


def draw_truss_structure(ax, model: dict, title: str, complete: bool = True) -> None:
    nodes = nodes_by_id(model)
    members = members_of(model)
    ax.add_collection(LineCollection(member_segments(nodes, members), colors="#4A4A4A", linewidths=0.55, zorder=2))
    xy = np.asarray(list(nodes.values()), dtype=float)
    ax.scatter(xy[:, 0], xy[:, 1], s=5.0, c=DARK, zorder=3)
    draw_pinned_support(ax, *nodes[1], size=0.9)
    draw_roller_support(ax, *nodes[11], size=0.9)
    if complete:
        for load in model["loads"]:
            x, y = nodes[int(load["node_id"])]
            draw_load_arrow(ax, x, y, float(load.get("fx", 0.0)), float(load.get("fy", 0.0)))
    setup_panel(ax, title)
    set_limits(ax, nodes, xpad=1.25, ypad_bottom=1.35, ypad_top=1.75)


def draw_truss_geometry_missing(ax, model: dict, title: str) -> None:
    nodes = nodes_by_id(model)
    members = members_of(model)
    groups = classify_members(nodes, members)
    regular = groups["horizontal"] + groups["vertical"] + groups["diagonal"]
    ax.add_collection(LineCollection(member_segments(nodes, regular), colors=LIGHT, linewidths=0.42, zorder=1))
    xy = np.asarray(list(nodes.values()), dtype=float)
    ax.scatter(xy[:, 0], xy[:, 1], s=3.8, c="#B8B8B8", zorder=2)
    draw_pinned_support(ax, *nodes[1], size=0.9)
    draw_roller_support(ax, *nodes[11], size=0.9)
    setup_panel(ax, title)
    set_limits(ax, nodes, xpad=3.0, ypad_bottom=2.45, ypad_top=1.2)
    ax.annotate("", xy=(0.0, -1.30), xytext=(4.0, -1.30), arrowprops=dict(arrowstyle="<->", color=RED, lw=0.9), clip_on=False)
    ax.annotate("", xy=(-1.55, 0.0), xytext=(-1.55, 3.0), arrowprops=dict(arrowstyle="<->", color=RED, lw=0.9), clip_on=False)
    ax.plot([0, 40], [0, 0], color=RED, lw=0.82, ls=(0, (3, 2)), zorder=4)
    ax.plot([0, 0], [0, 12], color=RED, lw=0.82, ls=(0, (3, 2)), zorder=4)


def draw_truss_topology_missing(ax, model: dict, title: str) -> None:
    nodes = nodes_by_id(model)
    members = members_of(model)
    groups = classify_members(nodes, members)
    ax.add_collection(LineCollection(member_segments(nodes, groups["horizontal"] + groups["vertical"]), colors="#777777", linewidths=0.54, zorder=2))
    ax.add_collection(LineCollection(member_segments(nodes, groups["diagonal"]), colors=RED, linewidths=0.8, linestyles=(0, (4, 2)), zorder=3))
    xy = np.asarray(list(nodes.values()), dtype=float)
    ax.scatter(xy[:, 0], xy[:, 1], s=4.5, c=DARK, zorder=4)
    draw_pinned_support(ax, *nodes[1], size=0.9)
    draw_roller_support(ax, *nodes[11], size=0.9)
    setup_panel(ax, title)
    set_limits(ax, nodes, xpad=1.25, ypad_bottom=0.95, ypad_top=1.35)
    ax.text(20.0, 6.1, "?", color=RED, fontsize=28, ha="center", va="center", fontweight="bold", zorder=8)


def draw_truss_load_missing(ax, model: dict, title: str) -> None:
    nodes = nodes_by_id(model)
    members = members_of(model)
    ax.add_collection(LineCollection(member_segments(nodes, members), colors="#5A5A5A", linewidths=0.5, zorder=2))
    xy = np.asarray(list(nodes.values()), dtype=float)
    ax.scatter(xy[:, 0], xy[:, 1], s=4.5, c=DARK, zorder=3)
    draw_pinned_support(ax, *nodes[1], size=0.9)
    draw_roller_support(ax, *nodes[11], size=0.9)
    for nid in range(45, 56):
        x, y = nodes[nid]
        draw_load_arrow(ax, x, y, 1.0, -1.0, color=RED, dashed=True)
    ax.plot([0.0, 40.0], [12.65, 12.65], color=RED, lw=0.9, ls=(0, (4, 2)), zorder=5)
    setup_panel(ax, title)
    set_limits(ax, nodes, xpad=1.25, ypad_bottom=1.35, ypad_top=2.05)


def draw_frame_structure(ax, model: dict, title: str, complete: bool = True) -> None:
    nodes = nodes_by_id(model)
    members = members_of(model)
    groups = classify_members(nodes, members)
    section_colors = {
        "lower_columns": GREEN,
        "upper_columns": PURPLE,
        "beams": ORANGE,
    }
    for section, color in section_colors.items():
        selected = [member for member in members if member.get("section_group") == section]
        if selected:
            ax.add_collection(LineCollection(member_segments(nodes, selected), colors=color, linewidths=1.0, zorder=2))
    rest = [member for member in members if not member.get("section_group")]
    if rest:
        ax.add_collection(LineCollection(member_segments(nodes, rest), colors=DARK, linewidths=0.8, zorder=2))
    xy = np.asarray(list(nodes.values()), dtype=float)
    ax.scatter(xy[:, 0], xy[:, 1], s=7.0, c=DARK, zorder=3)
    for support in model["supports"]:
        draw_fixed_support(ax, *nodes[int(support["node_id"])])
    if complete:
        for load in model["loads"]:
            x, y = nodes[int(load["node_id"])]
            draw_load_arrow(ax, x, y, float(load.get("fx", 0.0)), float(load.get("fy", 0.0)))
    setup_panel(ax, title)
    set_limits(ax, nodes, xpad=1.55, ypad_bottom=1.20, ypad_top=1.40)


def draw_frame_support_missing(ax, model: dict, title: str) -> None:
    nodes = nodes_by_id(model)
    members = members_of(model)
    ax.add_collection(LineCollection(member_segments(nodes, members), colors="#656565", linewidths=0.62, zorder=2))
    xy = np.asarray(list(nodes.values()), dtype=float)
    ax.scatter(xy[:, 0], xy[:, 1], s=5.6, c=DARK, zorder=3)
    for nid in range(1, 6):
        x, y = nodes[nid]
        draw_fixed_support(ax, x, y, color=RED)
        ax.scatter([x], [y], s=42, facecolors="none", edgecolors=RED, linewidths=1.0, zorder=6)
    setup_panel(ax, title)
    set_limits(ax, nodes, xpad=1.55, ypad_bottom=1.20, ypad_top=1.40)


def draw_frame_section_missing(ax, model: dict, title: str) -> None:
    nodes = nodes_by_id(model)
    members = members_of(model)
    groups = classify_members(nodes, members)
    ax.add_collection(LineCollection(member_segments(nodes, groups["column"]), colors=RED, linewidths=0.9, linestyles=(0, (4, 2)), zorder=3))
    ax.add_collection(LineCollection(member_segments(nodes, groups["beam"]), colors=BLUE, linewidths=0.9, linestyles=(0, (2, 2)), zorder=2))
    xy = np.asarray(list(nodes.values()), dtype=float)
    ax.scatter(xy[:, 0], xy[:, 1], s=5.6, c=DARK, zorder=4)
    for nid in range(1, 6):
        draw_fixed_support(ax, *nodes[nid])
    setup_panel(ax, title)
    set_limits(ax, nodes, xpad=1.55, ypad_bottom=1.20, ypad_top=1.40)


def draw_frame_load_missing(ax, model: dict, title: str) -> None:
    nodes = nodes_by_id(model)
    members = members_of(model)
    ax.add_collection(LineCollection(member_segments(nodes, members), colors="#5E5E5E", linewidths=0.62, zorder=2))
    xy = np.asarray(list(nodes.values()), dtype=float)
    ax.scatter(xy[:, 0], xy[:, 1], s=5.6, c=DARK, zorder=3)
    for nid in range(1, 6):
        draw_fixed_support(ax, *nodes[nid])
    for story in range(1, 9):
        for bay in range(5):
            nid = story * 5 + bay + 1
            x, y = nodes[nid]
            draw_load_arrow(ax, x, y, 1.0, -1.0, color=RED, dashed=False)
    for story in range(1, 9):
        y = story * 3.6
        ax.text(25.1, y, "?", color=RED, fontsize=11.5, ha="left", va="center", fontweight="bold")
    setup_panel(ax, title)
    set_limits(ax, nodes, xpad=2.20, ypad_bottom=1.20, ypad_top=1.40)


def add_panel_caption(ax, text: str) -> None:
    ax.text(
        0.03,
        0.035,
        text,
        transform=ax.transAxes,
        fontsize=6.0,
        color="#303030",
        ha="left",
        va="bottom",
        bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="#D0D0D0", lw=0.45, alpha=0.90),
        zorder=12,
    )


def save_figure(fig, stem: Path) -> list[Path]:
    outputs = [stem.with_suffix(".png"), stem.with_suffix(".pdf"), stem.with_suffix(".svg")]
    fig.savefig(outputs[0], dpi=600, bbox_inches="tight", pad_inches=0.03, facecolor="white")
    fig.savefig(outputs[1], bbox_inches="tight", pad_inches=0.03, facecolor="white")
    fig.savefig(outputs[2], bbox_inches="tight", pad_inches=0.03, facecolor="white")
    plt.close(fig)
    return outputs


def make_truss_figure(model: dict, interactions: dict) -> list[Path]:
    fig, axes = plt.subplots(2, 2, figsize=(8.9, 3.95))
    flat_axes = axes.ravel()
    draw_truss_structure(flat_axes[0], model, "(a) 完整复杂桁架输入", complete=True)
    draw_truss_geometry_missing(flat_axes[1], model, "(b) 缺失几何生成规则")
    draw_truss_topology_missing(flat_axes[2], model, "(c) 缺失斜杆拓扑规则")
    draw_truss_load_missing(flat_axes[3], model, "(d) 缺失荷载作用范围")

    fig.subplots_adjust(left=0.055, right=0.985, top=0.925, bottom=0.075, wspace=0.085, hspace=0.18)
    return save_figure(fig, OUT_DIR / "input_validation_truss_four_panel")


def make_frame_figure(model: dict, interactions: dict) -> list[Path]:
    fig, axes = plt.subplots(2, 2, figsize=(7.3, 8.6))
    flat_axes = axes.ravel()
    draw_frame_structure(flat_axes[0], model, "(a) 完整复杂刚架输入", complete=True)
    draw_frame_support_missing(flat_axes[1], model, "(b) 缺失支座自由度")
    draw_frame_section_missing(flat_axes[2], model, "(c) 缺失截面分组分配")
    draw_frame_load_missing(flat_axes[3], model, "(d) 缺失楼层荷载规则")

    fig.subplots_adjust(left=0.065, right=0.985, top=0.955, bottom=0.045, wspace=0.18, hspace=0.16)
    return save_figure(fig, OUT_DIR / "input_validation_frame_four_panel")


def main() -> None:
    choose_font()
    truss_model = load_json(TRUSS_DIR / "ground_truth.json")
    frame_model = load_json(FRAME_DIR / "ground_truth.json")
    truss_interactions = load_json(TRUSS_DIR / "interactions.json")
    frame_interactions = load_json(FRAME_DIR / "interactions.json")

    outputs = []
    outputs.extend(make_truss_figure(truss_model, truss_interactions))
    outputs.extend(make_frame_figure(frame_model, frame_interactions))

    for output in outputs:
        print(output)


if __name__ == "__main__":
    main()
