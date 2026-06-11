"""
创建刚架结果图 - 三个子图横向排列
(a) 智能体计算的变形图
(b) Abaqus参考解云图
(c) 两个散点图（水平位移和竖向位移）左右排列
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm

# 路径设置
CASE_DIR = Path(r"E:\agent\experiments\calculation_reliability\complete_model_validation\case11_complex_frame")
OUT_DIR = Path(r"E:\agent\outputs\paper_figures")
OUT_DIR.mkdir(parents=True, exist_ok=True)

# 颜色设置
BLUE = "#4C78A8"
ORANGE = "#E45756"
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


def get_displaced_nodes(nodes: dict, disp: dict, scale: float = 500.0) -> dict[int, tuple[float, float]]:
    """获取变形后的节点坐标"""
    displaced = {}
    for nid, (x, y) in nodes.items():
        ux, uy = disp.get(nid, (0.0, 0.0))
        displaced[nid] = (x + ux * scale, y + uy * scale)
    return displaced


def get_displacement_magnitude(results: dict, members: list[dict]) -> np.ndarray:
    """获取单元中点处的位移大小（用于云图）"""
    node_disp = results["node_displacements"]
    magnitudes = []
    for m in members:
        n1, n2 = int(m["node1"]), int(m["node2"])
        ux1 = float(node_disp[str(n1)].get("ux", 0.0))
        uy1 = float(node_disp[str(n1)].get("uy", 0.0))
        ux2 = float(node_disp[str(n2)].get("ux", 0.0))
        uy2 = float(node_disp[str(n2)].get("uy", 0.0))
        # 单元中点位移
        uxm = (ux1 + ux2) / 2
        uym = (uy1 + uy2) / 2
        mag = math.hypot(uxm, uym) * 1000.0  # 转换为mm
        magnitudes.append(mag)
    return np.asarray(magnitudes, dtype=float)


def set_frame_limits(ax, nodes, xpad: float = 1.4, ypad_bottom: float = 1.2, ypad_top: float = 1.2) -> None:
    xy = np.asarray(list(nodes.values()), dtype=float)
    ax.set_xlim(float(xy[:, 0].min()) - xpad, float(xy[:, 0].max()) + xpad)
    ax.set_ylim(float(xy[:, 1].min()) - ypad_bottom, float(xy[:, 1].max()) + ypad_top)


def clean_panel(ax, label: str) -> None:
    ax.set_title(label, loc="left", fontsize=12, fontweight="bold", pad=4.0)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_color("#4B4B4B")
        spine.set_linewidth(0.8)


def draw_fixed_support(ax, x: float, y: float) -> None:
    ax.plot([x - 0.4, x + 0.4], [y - 0.35, y - 0.35], color=DARK, lw=0.9, zorder=4)
    for offset in np.linspace(-0.30, 0.30, 5):
        ax.plot([x + offset - 0.08, x + offset + 0.02], [y - 0.55, y - 0.35], color=DARK, lw=0.65, zorder=4)


def draw_framework_deformation(ax, nodes, members, disp, scale: float = 500.0) -> None:
    """绘制刚架变形图 - 基于位移的云图着色"""
    # 获取变形后坐标
    displaced_nodes = get_displaced_nodes(nodes, disp, scale)

    # 获取位移大小用于着色
    disp_mag = get_displacement_magnitude({"node_displacements": {k: {"ux": v[0], "uy": v[1]} for k, v in disp.items()}}, members)

    # 创建颜色映射
    cmap = muted_coolwarm()
    norm = TwoSlopeNorm(vmin=0, vcenter=disp_mag.max()/2, vmax=disp_mag.max())

    # 绘制变形后的构件（云图效果）
    segments = member_segments(displaced_nodes, members)
    lc = LineCollection(
        segments,
        cmap=cmap,
        norm=norm,
        linewidths=2.0,
        capstyle="round",
    )
    lc.set_array(disp_mag)
    ax.add_collection(lc)

    # 绘制原始位置（灰色虚线）
    orig_segments = member_segments(nodes, members)
    orig_lc = LineCollection(orig_segments, colors="#AAAAAA", linewidths=0.8, linestyle="--", alpha=0.6)
    ax.add_collection(orig_lc)

    # 绘制节点
    xy_disp = np.asarray(list(displaced_nodes.values()), dtype=float)
    ax.scatter(xy_disp[:, 0], xy_disp[:, 1], s=25, c="#222222", zorder=3, edgecolors="white", linewidths=0.5)

    # 添加颜色条
    return lc, disp_mag.max()


def draw_abaqus_cloud(ax, nodes, members, abaqus_disp, scale: float = 500.0) -> None:
    """绘制Abaqus云图风格的变形图"""
    # 获取变形后坐标
    displaced_nodes = get_displaced_nodes(nodes, abaqus_disp, scale)

    # 获取位移大小用于着色
    disp_mag = get_displacement_magnitude({"node_displacements": {k: {"ux": v[0], "uy": v[1]} for k, v in abaqus_disp.items()}}, members)

    # 创建颜色映射
    cmap = muted_coolwarm()
    norm = TwoSlopeNorm(vmin=0, vcenter=disp_mag.max()/2, vmax=disp_mag.max())

    # 绘制变形后的构件（云图效果）
    segments = member_segments(displaced_nodes, members)
    lc = LineCollection(
        segments,
        cmap=cmap,
        norm=norm,
        linewidths=2.5,
        capstyle="round",
    )
    lc.set_array(disp_mag)
    ax.add_collection(lc)

    # 绘制节点
    xy_disp = np.asarray(list(displaced_nodes.values()), dtype=float)
    ax.scatter(xy_disp[:, 0], xy_disp[:, 1], s=20, c="#222222", zorder=3, edgecolors="white", linewidths=0.5)

    return lc, disp_mag.max()


def draw_displacement_scatter(ax, fw_disp, abq_disp, component: str = "ux"):
    """
    绘制位移散点图
    component: "ux" 或 "uy"
    """
    node_ids = sorted(fw_disp.keys())

    if component == "ux":
        fw_vals = np.asarray([fw_disp[nid][0] for nid in node_ids], dtype=float) * 1000.0  # m -> mm
        abq_vals = np.asarray([abq_disp[nid][0] for nid in node_ids], dtype=float) * 1000.0
        label = "水平位移"
        color = BLUE
        marker = "o"
    else:
        fw_vals = np.asarray([fw_disp[nid][1] for nid in node_ids], dtype=float) * 1000.0
        abq_vals = np.asarray([abq_disp[nid][1] for nid in node_ids], dtype=float) * 1000.0
        label = "竖直位移"
        color = ORANGE
        marker = "s"

    # 计算范围并添加padding
    all_vals = np.concatenate([fw_vals, abq_vals])
    lo = float(all_vals.min())
    hi = float(all_vals.max())
    pad = 0.1 * (hi - lo)
    lo -= pad
    hi += pad

    # 绘制y=x参考线
    ax.plot([lo, hi], [lo, hi], color="#888888", lw=1.0, ls="--", zorder=1, label="y=x")

    # 绘制散点
    ax.scatter(abq_vals, fw_vals, s=60, c=color, marker=marker, edgecolors="white", linewidths=0.5, alpha=0.85, label=label, zorder=2)

    # 设置等比例坐标轴
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_aspect("equal", adjustable="box")

    # 设置坐标轴标签
    ax.set_xlabel("abaqus参考解 / mm", fontsize=10, labelpad=2)
    ax.set_ylabel("智能体解 / mm", fontsize=10, labelpad=2)

    # 移除网格线
    ax.grid(False)

    # 设置刻度
    ax.tick_params(axis="both", labelsize=8, length=3, width=0.6, pad=2)

    # 设置边框
    for spine in ax.spines.values():
        spine.set_color("#4B4B4B")
        spine.set_linewidth(0.8)

    # 添加图例
    ax.legend(loc="upper left", fontsize=9, frameon=False, handlelength=1.5)


def main() -> None:
    choose_font()

    # 加载数据
    model = load_json(CASE_DIR / "completed_model.json")
    framework = load_json(CASE_DIR / "framework_results.json")
    abaqus = load_json(CASE_DIR / "abaqus_results.json")

    nodes = node_dict(model)
    members = sorted(model["members"], key=lambda item: item["id"])
    fw_disp = displacement_map(framework)
    abq_disp = displacement_map(abaqus)

    # 创建图形 - 1行3列布局
    fig = plt.figure(figsize=(15, 5))

    # (a) 智能体变形图
    ax_a = fig.add_axes([0.03, 0.12, 0.28, 0.82])
    lc_fw, max_disp_fw = draw_framework_deformation(ax_a, nodes, members, fw_disp, scale=500.0)
    clean_panel(ax_a, "(a) 智能体数值解")
    set_frame_limits(ax_a, nodes, xpad=1.5, ypad_bottom=1.2, ypad_top=1.5)

    # 添加颜色条
    cax_fw = fig.add_axes([0.305, 0.55, 0.012, 0.25])
    norm_fw = TwoSlopeNorm(vmin=0, vcenter=max_disp_fw/2, vmax=max_disp_fw)
    sm = plt.cm.ScalarMappable(cmap=muted_coolwarm(), norm=norm_fw)
    sm.set_array([])
    cbar_fw = fig.colorbar(sm, cax=cax_fw, orientation="vertical")
    cbar_fw.set_label("U / mm", fontsize=9, labelpad=2)
    cbar_fw.ax.tick_params(labelsize=8, length=2.2, width=0.5)
    cbar_fw.outline.set_linewidth(0.5)

    # (b) Abaqus云图
    ax_b = fig.add_axes([0.36, 0.12, 0.28, 0.82])
    lc_abq, max_disp_abq = draw_abaqus_cloud(ax_b, nodes, members, abq_disp, scale=500.0)
    clean_panel(ax_b, "(b) Abaqus参考解")
    set_frame_limits(ax_b, nodes, xpad=1.5, ypad_bottom=1.2, ypad_top=1.5)

    # 添加颜色条
    cax_abq = fig.add_axes([0.635, 0.55, 0.012, 0.25])
    norm_abq = TwoSlopeNorm(vmin=0, vcenter=max_disp_abq/2, vmax=max_disp_abq)
    sm_abq = plt.cm.ScalarMappable(cmap=muted_coolwarm(), norm=norm_abq)
    sm_abq.set_array([])
    cbar_abq = fig.colorbar(sm_abq, cax=cax_abq, orientation="vertical")
    cbar_abq.set_label("U / mm", fontsize=9, labelpad=2)
    cbar_abq.ax.tick_params(labelsize=8, length=2.2, width=0.5)
    cbar_abq.outline.set_linewidth(0.5)

    # (c) 散点图 - 两个子图左右排列
    # 水平位移散点图
    ax_c1 = fig.add_axes([0.72, 0.52, 0.24, 0.38])
    draw_displacement_scatter(ax_c1, fw_disp, abq_disp, component="ux")
    ax_c1.set_title("(c)", loc="left", fontsize=12, fontweight="bold", pad=4.0)

    # 竖向位移散点图
    ax_c2 = fig.add_axes([0.72, 0.12, 0.24, 0.38])
    draw_displacement_scatter(ax_c2, fw_disp, abq_disp, component="uy")

    # 保存图片
    stem = OUT_DIR / "complex_frame_result_three_panel"
    fig.savefig(stem.with_suffix(".png"), dpi=300, bbox_inches="tight", pad_inches=0.02, facecolor="white")
    fig.savefig(stem.with_suffix(".pdf"), bbox_inches="tight", pad_inches=0.02, facecolor="white")
    fig.savefig(stem.with_suffix(".svg"), bbox_inches="tight", pad_inches=0.02, facecolor="white")
    plt.close(fig)

    print(f"图片已保存到:")
    print(f"  {stem.with_suffix('.png')}")
    print(f"  {stem.with_suffix('.pdf')}")
    print(f"  {stem.with_suffix('.svg')}")


if __name__ == "__main__":
    main()
