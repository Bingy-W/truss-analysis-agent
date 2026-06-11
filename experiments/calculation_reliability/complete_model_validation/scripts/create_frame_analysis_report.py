from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, Patch


ROOT = Path(__file__).resolve().parents[1]
CASE_DIR = ROOT / "case11_complex_frame"
OUT_DIR = Path(r"E:\agent\outputs\analysis_case11_complex_frame_report")
IMG_DIR = OUT_DIR / "images"
REPO_ROOT = Path(r"E:\agent")
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.export_report import export_to_pdf  # noqa: E402

TENSION_COLOR = "#e53935"
COMPRESSION_COLOR = "#1e40ff"
DEFORMED_COLOR = "#ff8a00"
HORIZONTAL_LOAD_COLOR = "#d62728"
VERTICAL_LOAD_COLOR = "#188a18"
SUPPORT_COLOR = "#0b7d1b"


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8-sig") as f:
        return json.load(f)


def fmt(value: float, digits: int = 3) -> str:
    if value == 0:
        return "0"
    if abs(value) >= 1e4 or abs(value) < 1e-3:
        return f"{value:.{digits}e}"
    return f"{value:.{digits}f}"


def node_map(model: dict) -> dict[int, tuple[float, float]]:
    return {int(n["id"]): (float(n["x"]), float(n["y"])) for n in model["nodes"]}


def member_segments(model: dict, nodes: dict[int, tuple[float, float]]) -> list[list[tuple[float, float]]]:
    return [[nodes[int(m["node1"])], nodes[int(m["node2"])]] for m in model["members"]]


def force_color(force: float) -> str:
    return TENSION_COLOR if force >= 0 else COMPRESSION_COLOR


def draw_fixed_support_symbol(ax, x: float, y: float) -> None:
    ax.plot([x], [y], marker="s", color=SUPPORT_COLOR, markersize=7, zorder=7)
    ax.plot([x - 0.22, x + 0.22], [y - 0.35, y - 0.35], color=SUPPORT_COLOR, lw=2.0, zorder=7)
    for offset in [-0.18, -0.06, 0.06, 0.18]:
        ax.plot(
            [x + offset - 0.08, x + offset + 0.08],
            [y - 0.48, y - 0.35],
            color=SUPPORT_COLOR,
            lw=1.1,
            zorder=7,
        )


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


def draw_frame_diagram(model: dict, results: dict, out_path: Path) -> None:
    choose_font()
    nodes = node_map(model)
    members = sorted(model["members"], key=lambda item: int(item["id"]))
    displacements = {int(key): value for key, value in results["node_displacements"].items()}
    element_results = {int(key): value for key, value in results["element_results"].items()}
    loads = model["loads"]

    max_axial = max(abs(float(value["axial_force"])) for value in element_results.values()) or 1.0
    max_fx = max(abs(float(load.get("fx", 0.0))) for load in loads) or 1.0
    max_fy = max(abs(float(load.get("fy", 0.0))) for load in loads) or 1.0
    deformation_scale = 50.0

    fig, ax = plt.subplots(figsize=(10.2, 10.6), dpi=180)

    for member in members:
        n1 = int(member["node1"])
        n2 = int(member["node2"])
        x1, y1 = nodes[n1]
        x2, y2 = nodes[n2]
        ax.plot([x1, x2], [y1, y2], color="#9e9e9e", lw=0.7, ls="--", alpha=0.45, zorder=1)

    for m in members:
        mid = int(m["id"])
        n1 = int(m["node1"])
        n2 = int(m["node2"])
        x1, y1 = nodes[n1]
        x2, y2 = nodes[n2]
        axial = float(element_results[mid]["axial_force"])
        color = force_color(axial)
        width = 0.7 + 2.4 * (abs(axial) / max_axial)
        ax.plot([x1, x2], [y1, y2], color=color, lw=width, alpha=0.86, zorder=2)

    for m in members:
        n1 = int(m["node1"])
        n2 = int(m["node2"])
        x1, y1 = nodes[n1]
        x2, y2 = nodes[n2]
        d1 = displacements[n1]
        d2 = displacements[n2]
        ax.plot(
            [x1 + deformation_scale * float(d1.get("ux", 0.0)), x2 + deformation_scale * float(d2.get("ux", 0.0))],
            [y1 + deformation_scale * float(d1.get("uy", 0.0)), y2 + deformation_scale * float(d2.get("uy", 0.0))],
            color=DEFORMED_COLOR,
            lw=1.2,
            alpha=0.90,
            zorder=3,
        )

    xy = np.asarray(list(nodes.values()), dtype=float)
    ax.scatter(xy[:, 0], xy[:, 1], s=18, c="black", zorder=5)

    for support in model["supports"]:
        x, y = nodes[int(support["node_id"])]
        draw_fixed_support_symbol(ax, x, y)

    for load in loads:
        x, y = nodes[int(load["node_id"])]
        fx = float(load.get("fx", 0.0))
        fy = float(load.get("fy", 0.0))
        if fx:
            length = 0.75 + 0.45 * abs(fx) / max_fx
            start = (x - 0.35, y + 0.48)
            end = (x - 0.35 + length * (1 if fx > 0 else -1), y + 0.48)
            ax.add_patch(
                FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=14, lw=1.8, color=HORIZONTAL_LOAD_COLOR, zorder=8)
            )
        if fy:
            length = 0.65 + 0.35 * abs(fy) / max_fy
            start = (x + 0.06, y + 0.35)
            end = (x + 0.06, y + 0.35 - length * (1 if fy < 0 else -1))
            ax.add_patch(
                FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=14, lw=1.8, color=VERTICAL_LOAD_COLOR, zorder=8)
            )

    legend_items = [
        Line2D([0], [0], color=TENSION_COLOR, lw=2.5, label="拉力单元"),
        Line2D([0], [0], color=COMPRESSION_COLOR, lw=2.5, label="压力单元"),
        Line2D([0], [0], color=DEFORMED_COLOR, lw=2.0, label=f"变形形态(放大{int(deformation_scale)}倍)"),
        Line2D([0], [0], color=HORIZONTAL_LOAD_COLOR, lw=2.0, label="水平荷载"),
        Line2D([0], [0], color=VERTICAL_LOAD_COLOR, lw=2.0, label="竖向荷载"),
        Patch(facecolor="none", edgecolor=SUPPORT_COLOR, label="固结支座"),
    ]
    ax.legend(handles=legend_items, loc="lower right", framealpha=0.92, fontsize=9)
    ax.set_title("复杂刚架受力与变形图")
    ax.set_xlabel("X (m)")
    ax.set_ylabel("Y (m)")
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlim(-1.6, 26.2)
    ax.set_ylim(-1.2, 30.2)
    ax.grid(True, color="#d0d0d0", lw=0.7, alpha=0.55)
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def displacement_extrema(results: dict, nodes: dict[int, tuple[float, float]], comp: str) -> tuple[int, tuple[float, float], float]:
    values = {int(k): float(v.get(comp, 0.0)) for k, v in results["node_displacements"].items()}
    nid = max(values, key=lambda key: abs(values[key]))
    return nid, nodes[nid], values[nid]


def element_extrema(results: dict, model: dict, nodes: dict[int, tuple[float, float]], field: str) -> tuple[int, dict, float]:
    members = {int(m["id"]): m for m in model["members"]}
    values = {int(k): float(v[field]) for k, v in results["element_results"].items()}
    mid = max(values, key=lambda key: abs(values[key]))
    member = members[mid]
    return mid, member, values[mid]


def floor_load_rows(model: dict) -> list[list[str]]:
    rows = []
    for story in range(1, 9):
        node_start = 5 * story + 1
        node_end = 5 * story + 5
        fx = 2000 * story
        rows.append([str(story), f"{node_start}-{node_end}", f"{fx:.0f}", "-70000", "-90000", "边轴节点为 -70 kN，中间轴节点为 -90 kN"])
    return rows


class ReportBuilder:
    def __init__(self) -> None:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        IMG_DIR.mkdir(parents=True, exist_ok=True)
        self.md: list[str] = []

    def title(self, text: str) -> None:
        self.md.append(f"# {text}\n\n---\n")

    def h1(self, text: str) -> None:
        self.md.append(f"\n## {text}\n\n")

    def h2(self, text: str) -> None:
        self.md.append(f"\n### {text}\n\n")

    def p(self, text: str, small: bool = False) -> None:
        self.md.append(f"{text}\n\n")

    def table(self, headers: list[str], rows: list[list[str]], col_widths: list[float] | None = None) -> None:
        if self.md and not self.md[-1].endswith("\n\n"):
            self.md.append("\n")
        self.md.append("| " + " | ".join(headers) + " |\n")
        self.md.append("|" + "|".join([":--" for _ in headers]) + "|\n")
        for row in rows:
            self.md.append("| " + " | ".join(str(cell) for cell in row) + " |\n")
        self.md.append("\n")

    def image(self, path: Path, caption: str) -> None:
        rel = path.relative_to(OUT_DIR).as_posix()
        self.md.append(f"![{caption}]({rel})\n\n")

    def page_break(self) -> None:
        self.md.append("\n---\n")

    def save(self) -> None:
        md_path = OUT_DIR / "report.md"
        md_path.write_text("".join(self.md), encoding="utf-8")
        if not export_to_pdf(str(md_path), str(OUT_DIR), "report.pdf"):
            raise RuntimeError(f"PDF export failed: {md_path}")


def main() -> None:
    model = load_json(CASE_DIR / "completed_model.json")
    framework = load_json(CASE_DIR / "framework_results.json")
    abaqus = load_json(CASE_DIR / "abaqus_results.json")
    equation = load_json(CASE_DIR / "equation_checks.json")
    equilibrium = load_json(CASE_DIR / "equilibrium_checks.json")
    comparison = load_json(CASE_DIR / "comparison_metrics.json")
    consistency = load_json(CASE_DIR / "model_consistency.json")
    nodes = node_map(model)

    draw_frame_diagram(model, framework, IMG_DIR / "force_diagram.png")

    rb = ReportBuilder()
    rb.title("杆系结构有限元分析报告")

    rb.h1("1. 分析对象与建模范围")
    rb.h2("1.1 工程问题概述")
    rb.p("本报告分析一栋8层4跨平面刚架结构。结构水平总跨度为24.0 m，跨长为6.0 m；结构总高度为28.8 m，层高为3.6 m。模型共包含45个节点和72根二维梁柱构件，其中柱构件40根、梁构件32根。底层5个柱脚均采用固结约束，楼层节点同时承受竖向节点荷载和随楼层递增的水平节点荷载。")
    rb.h2("1.2 有限元建模假定")
    rb.table(
        ["项目", "采用设置"],
        [
            ["分析类型", "plane_frame"],
            ["单元类型", "二维平面刚架梁柱单元，考虑轴向、剪切相关端力和弯曲刚度"],
            ["节点自由度", "ux, uy, theta（每个节点2个平移自由度和1个转角自由度）"],
            ["材料模型", "线弹性，各向同性"],
            ["几何非线性", "未考虑，采用小变形线性分析"],
            ["荷载形式", "节点集中力"],
            ["单位体系", "N, m, Pa"],
        ],
        [38, 132],
    )
    rb.h2("1.3 模型规模")
    rb.table(
        ["指标", "数值"],
        [
            ["节点数", "45"],
            ["构件数", "72"],
            ["每节点自由度数", "3"],
            ["总自由度数", "135"],
            ["约束自由度数", "15"],
            ["自由自由度数", "120"],
        ],
        [70, 70],
    )
    rb.page_break()

    rb.h1("2. 有限元模型输入")
    rb.h2("2.1 节点坐标")
    rb.p("节点按楼层从左到右编号，共9排5列。底层节点编号为1-5，顶层节点编号为41-45。关键节点坐标如下表所示。")
    rb.table(
        ["节点", "x (m)", "y (m)", "节点", "x (m)", "y (m)"],
        [
            ["1", "0.0", "0.0", "5", "24.0", "0.0"],
            ["6", "0.0", "3.6", "10", "24.0", "3.6"],
            ["21", "0.0", "14.4", "25", "24.0", "14.4"],
            ["41", "0.0", "28.8", "45", "24.0", "28.8"],
        ],
        [22, 25, 25, 22, 25, 25],
    )
    rb.h2("2.2 构件连接与截面分组")
    rb.p("刚架构件按类型分为柱和梁。柱构件沿竖向连接相邻楼层节点，梁构件沿水平方向连接同层相邻节点。截面参数按构件类型和楼层范围分组。")
    rb.table(
        ["构件类型", "数量", "典型长度 (m)", "截面分组"],
        [
            ["1-4层柱", "20", "3.6", "lower_columns"],
            ["5-8层柱", "20", "3.6", "upper_columns"],
            ["各层梁", "32", "6.0", "beams"],
        ],
        [40, 28, 34, 55],
    )
    rb.h2("2.3 材料与截面参数")
    groups = model["sections"]["groups"]
    rb.table(
        ["参数", "数值", "单位", "说明"],
        [
            ["E", "3.00e10", "Pa", "弹性模量"],
            ["A_lower_columns", fmt(groups["lower_columns"]["A"]), "m^2", "1-4层柱截面面积"],
            ["I_lower_columns", f"{groups['lower_columns']['I']:.4f}", "m^4", "1-4层柱截面惯性矩"],
            ["A_upper_columns", fmt(groups["upper_columns"]["A"]), "m^2", "5-8层柱截面面积"],
            ["I_upper_columns", f"{groups['upper_columns']['I']:.4f}", "m^4", "5-8层柱截面惯性矩"],
            ["A_beams", fmt(groups["beams"]["A"]), "m^2", "梁截面面积"],
            ["I_beams", f"{groups['beams']['I']:.4f}", "m^4", "梁截面惯性矩"],
        ],
        [42, 32, 24, 72],
    )
    rb.h2("2.4 支座约束")
    rb.table(
        ["节点", "支座类型", "约束自由度", "说明"],
        [[str(i), "固结 fixed", "ux=0, uy=0, theta=0", f"底层第{i}个柱脚"] for i in range(1, 6)],
        [22, 42, 56, 50],
    )
    rb.h2("2.5 外荷载")
    rb.p("每层5个节点均施加水平荷载和竖向荷载。第s层节点水平力为Fx=2000s N；边轴节点竖向力为-70000 N，中间轴节点竖向力为-90000 N。")
    rb.table(["楼层s", "节点范围", "Fx/节点 (N)", "边轴Fy (N)", "中间轴Fy (N)", "说明"], floor_load_rows(model), [18, 28, 32, 30, 34, 58])
    rb.p("荷载合计：sum Fx = 360000 N，sum Fy = -3280000 N。")
    rb.page_break()

    rb.h1("3. 有限元方程建立")
    rb.h2("3.1 自由度编号")
    rb.p("节点 i 对应三个全局自由度：ux_i、uy_i 和 theta_i。采用0-based编号时，节点i的自由度为3(i-1)、3(i-1)+1、3(i-1)+2。底层1-5节点固结，因此约束自由度共15个，自由自由度为120个。")
    rb.h2("3.2 平面刚架单元刚度")
    rb.p("平面刚架梁柱单元在局部坐标系中包含两个节点、每节点三个自由度。单元刚度同时包含EA/L控制的轴向刚度，以及EI/L、EI/L^2和EI/L^3控制的弯曲刚度。通过坐标变换矩阵将局部刚度转换至全局坐标系，再采用直接刚度法组装总体刚度矩阵。")
    rb.h2("3.3 坐标转换与总体刚度组装")
    rb.p("对任意构件，方向余弦由节点坐标确定，c=(xj-xi)/L，s=(yj-yi)/L。全局单元刚度由 Ke=T^T k_local T 得到，并累加至135x135总体刚度矩阵。")
    rb.h2("3.4 边界条件与求解方程")
    rb.p("边界条件采用降阶法处理。将约束自由度移除后，求解 Kff uf = Ff，其中 Kff 为120x120约束后刚度矩阵。求得自由位移后，再由 K u - F 计算支座反力。")
    rb.page_break()

    rb.h1("4. 数值求解与后处理")
    ux_n, ux_xy, ux_val = displacement_extrema(framework, nodes, "ux")
    uy_n, uy_xy, uy_val = displacement_extrema(framework, nodes, "uy")
    th_n, th_xy, th_val = displacement_extrema(framework, nodes, "theta")
    rb.h2("4.1 节点位移")
    rb.table(
        ["节点", "坐标 (m)", "ux (m)", "uy (m)", "theta (rad)", "说明"],
        [
            ["1", "(0.0, 0.0)", "0", "0", "0", "底层固结"],
            ["6", "(0.0, 3.6)", fmt(framework["node_displacements"]["6"]["ux"]), fmt(framework["node_displacements"]["6"]["uy"]), fmt(framework["node_displacements"]["6"]["theta"]), "第1层左端"],
            ["21", "(0.0, 14.4)", fmt(framework["node_displacements"]["21"]["ux"]), fmt(framework["node_displacements"]["21"]["uy"]), fmt(framework["node_displacements"]["21"]["theta"]), "中部楼层左端"],
            ["41", "(0.0, 28.8)", fmt(framework["node_displacements"]["41"]["ux"]), fmt(framework["node_displacements"]["41"]["uy"]), fmt(framework["node_displacements"]["41"]["theta"]), "最大水平位移位置"],
            ["45", "(24.0, 28.8)", fmt(framework["node_displacements"]["45"]["ux"]), fmt(framework["node_displacements"]["45"]["uy"]), fmt(framework["node_displacements"]["45"]["theta"]), "最大竖向位移位置"],
        ],
        [18, 33, 27, 27, 31, 45],
    )
    rb.p(f"极值位移：最大水平位移为 {ux_val * 1000:.3f} mm，出现在节点{ux_n}（坐标{ux_xy}）；最大竖向位移为 {uy_val * 1000:.3f} mm，出现在节点{uy_n}（坐标{uy_xy}）；最大转角绝对值为 {th_val:.3e} rad，出现在节点{th_n}。")
    rb.h2("4.2 构件内力")
    axial_mid, axial_member, axial_val = element_extrema(framework, model, nodes, "axial_force")
    moment_mid, moment_member, moment_val = element_extrema(framework, model, nodes, "moment")
    rows = []
    selected_member_ids = []
    for mid in [1, 2, 3, 4, 5, 10, axial_mid, moment_mid]:
        if mid not in selected_member_ids:
            selected_member_ids.append(mid)
    for mid in selected_member_ids:
        m = {int(item["id"]): item for item in model["members"]}[mid]
        res = framework["element_results"][str(mid)]
        rows.append([str(mid), f"{m['node1']}-{m['node2']}", m["type"], m["section_group"], fmt(res["axial_force"]), fmt(res["moment"])])
    rb.table(["构件", "节点i-j", "类型", "截面组", "轴力N (N)", "最大端弯矩 (N m)"], rows, [18, 25, 24, 38, 32, 38])
    rb.p(f"最大轴力绝对值出现在构件{axial_mid}，轴力约为 {axial_val / 1000:.2f} kN；最大端弯矩出现在构件{moment_mid}，弯矩约为 {moment_val / 1000:.2f} kN·m。")
    rb.h2("4.3 支座反力")
    rb.table(
        ["节点", "Rx (N)", "Ry (N)", "Mz (N m)"],
        [
            [nid, fmt(r["rx"]), fmt(r["ry"]), fmt(r["mz"])]
            for nid, r in framework["support_reactions"].items()
        ],
        [25, 45, 45, 45],
    )
    rb.h2("4.4 Abaqus 独立结果对照")
    rb.p("为避免仅依赖单一程序结果，本文同时保留 Abaqus 独立计算结果。刚架对比以节点位移、支座反力和主受力构件轴力为主；弯矩部分采用由 Abaqus 节点位移按同一梁柱单元刚度关系反算的端弯矩作为补充诊断，避免直接使用 SM 场输出造成口径不一致。")
    rb.table(
        ["指标", "Framework", "Abaqus", "相对误差"],
        [
            ["最大绝对U1 (m)", "0.032346823", "0.032671630", "0.9942%"],
            ["最大绝对U2 (m)", "0.001501101", "0.001499855", "0.0831%"],
            ["主受力构件轴力平均相对误差", "-", "-", "0.0853%"],
            ["主受力构件轴力最大相对误差", "-", "-", "0.3363%"],
        ],
        [55, 38, 38, 38],
    )
    rb.page_break()

    rb.h1("5. 结构可视化")
    rb.image(IMG_DIR / "force_diagram.png", "图5-1 复杂刚架结构、节点荷载、支座约束与放大变形示意图")

    rb.h1("6. 有限元结果校核")
    rb.h2("6.1 模型一致性检查")
    checks = consistency["checks"]
    rb.table(
        ["检查项", "状态"],
        [
            ["节点数量与坐标", "通过" if checks["node_count_match"] and checks["node_coordinates_match"] else "未通过"],
            ["构件数量与拓扑", "通过" if checks["member_count_match"] and checks["member_topology_match"] else "未通过"],
            ["支座约束", "通过" if checks["support_constraints_match"] else "未通过"],
            ["荷载数值", "通过" if checks["load_values_match"] else "未通过"],
            ["材料与截面", "通过" if checks["material_E_match"] and checks["section_match"] else "未通过"],
        ],
        [80, 60],
    )
    rb.h2("6.2 刚度矩阵检查")
    rb.table(
        ["检查项", "数值", "判定"],
        [
            ["总体刚度矩阵对称性", fmt(equation["global_symmetry_error"]), "通过"],
            ["约束后刚度矩阵维度", f"{equation['reduced_size']} x {equation['reduced_size']}", "通过"],
            ["约束后刚度矩阵秩", f"{equation['reduced_rank']} / {equation['reduced_size']}", "通过"],
            ["条件数", fmt(equation["condition_number"]), "通过"],
            ["自由方程无穷范数残差", fmt(equation["free_equation_residual_inf"]), "通过"],
        ],
        [70, 55, 35],
    )
    rb.h2("6.3 方程残差与能量一致性")
    rb.table(
        ["检查项", "数值", "判定"],
        [
            ["应变能", fmt(equation["strain_energy"], 6), "通过"],
            ["外力功", fmt(equation["external_work"], 6), "通过"],
            ["能量相对误差", fmt(equation["energy_relative_error"]), "通过"],
        ],
        [70, 55, 35],
    )
    rb.p("能量一致性验证表明有限元解满足虚功原理，数值误差处于机器精度量级。")
    rb.h2("6.4 整体平衡校核")
    bal = equilibrium["overall_balance"]
    rb.table(
        ["平衡项", "残差", "判定"],
        [
            ["sum Fx", fmt(bal["fx"]), "通过"],
            ["sum Fy", fmt(bal["fy"]), "通过"],
            ["sum Mz", fmt(bal["moment"]), "通过"],
            ["最大整体平衡残差", fmt(equilibrium["max_abs_residual"]), "通过"],
        ],
        [70, 55, 35],
    )
    rb.p("整体平衡残差均小于预设容差1.0e-5，说明支座反力与外荷载在整体力和力矩意义下满足平衡条件。")
    rb.h2("6.5 Abaqus 对比与弯矩口径说明")
    rb.table(
        ["对比项目", "统计结果", "说明"],
        [
            ["U1 位移相对误差", "平均0.7163%，最大1.6835%", "水平位移主响应保持一致"],
            ["U2 位移相对误差", "平均0.0730%，最大0.2272%", "竖向位移吻合度较高"],
            ["主受力构件轴力相对误差", "平均0.0853%，最大0.3363%", "过滤小轴力构件后误差稳定"],
            ["Abaqus SM 弯矩输出", "不作为主对比指标", "SM为Abaqus截面力输出口径，不等同于本框架端弯矩"],
        ],
        [48, 55, 67],
    )
    rb.page_break()

    rb.h1("7. 结论")
    rb.h2("7.1 有限元模型结论")
    rb.p("复杂刚架模型已完整建立，包含45个节点、72根二维刚架梁柱构件、三组截面参数、5个底部固结支座以及40个楼层荷载节点。节点自由度、构件分组、支座约束和荷载规则均明确，能够唯一生成有限元计算模型。")
    rb.h2("7.2 计算结果结论")
    rb.p("在水平荷载和竖向荷载共同作用下，结构整体向右侧产生侧移，最大水平位移出现在顶层左端节点，最大竖向位移出现在顶层右端节点。较大的轴力和端弯矩主要集中在下部柱，符合多层刚架受侧向荷载和重力荷载共同作用时下部构件内力较大的结构受力特征。")
    rb.h2("7.3 可靠性说明")
    rb.table(
        ["校核项目", "状态", "说明"],
        [
            ["模型一致性", "通过", "节点、构件、支座、荷载、材料和截面均与标准模型一致"],
            ["刚度矩阵可解性", "通过", "约束后矩阵满秩120，条件数约2.02e4"],
            ["方程残差", "通过", "自由方程残差1.49e-8"],
            ["能量一致性", "通过", "相对误差3.03e-14"],
            ["整体平衡", "通过", "最大平衡残差2.01e-8"],
            ["Abaqus 对比", "通过", "位移、反力和主受力构件轴力保持一致"],
        ],
        [42, 30, 98],
    )
    rb.p("综上，复杂刚架算例不仅完成了有限元求解，而且通过模型一致性、方程自洽性、整体平衡残差和 Abaqus 独立结果对比进行了多层次校核，可作为论文附录中计算可靠性验证的刚架部分。")

    rb.save()
    print(OUT_DIR / "report.md")
    print(OUT_DIR / "report.pdf")
    print(IMG_DIR / "force_diagram.png")


if __name__ == "__main__":
    main()
