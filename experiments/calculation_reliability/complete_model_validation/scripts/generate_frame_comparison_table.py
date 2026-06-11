from __future__ import annotations

from pathlib import Path

from reliability_utils import read_json, validation_root


MAIN_FORCE_THRESHOLD = 1.0e5


def main() -> None:
    root = validation_root()
    case_dir = root / "case11_complex_frame"
    model = read_json(case_dir / "completed_model.json")
    framework = read_json(case_dir / "framework_results.json")
    abaqus = read_json(case_dir / "abaqus_results.json")
    node_coords = {int(node["id"]): (float(node["x"]), float(node["y"])) for node in model["nodes"]}
    report = _build_report(node_coords, framework, abaqus)
    path = case_dir / "frame_framework_vs_abaqus_table_fixed.md"
    path.write_text(report, encoding="utf-8")
    print(path)


def _build_report(node_coords, framework, abaqus) -> str:
    fw_nodes = framework["node_displacements"]
    abq_nodes = abaqus["node_displacements"]
    fw_reactions = framework["support_reactions"]
    abq_reactions = abaqus["support_reactions"]
    fw_elements = framework["element_results"]
    abq_elements = abaqus["element_results"]

    lines = [
        "# 刚架 Framework 与 Abaqus 数值对照表（E盘修正版）",
        "",
        "**说明**：采用 F 盘修复记录中的口径，使用补全模型坐标匹配；刚架内力主表采用主受力构件轴力，不把 Abaqus `SM` 原始截面输出作为主可靠性指标。",
        "",
        "## 1. 关键极值对照",
        "",
        "| 指标 | Framework | Abaqus | 相对误差 |",
        "|---|---:|---:|---:|",
    ]
    fw_max_u1 = max(abs(v["ux"]) for v in fw_nodes.values())
    fw_max_u2 = max(abs(v["uy"]) for v in fw_nodes.values())
    abq_max_u1 = max(abs(v["ux"]) for v in abq_nodes.values())
    abq_max_u2 = max(abs(v["uy"]) for v in abq_nodes.values())
    lines.append(f"| 最大绝对 U1 | {fw_max_u1:.9f} | {abq_max_u1:.9f} | {_pct(abs(fw_max_u1 - abq_max_u1), abq_max_u1)} |")
    lines.append(f"| 最大绝对 U2 | {fw_max_u2:.9f} | {abq_max_u2:.9f} | {_pct(abs(fw_max_u2 - abq_max_u2), abq_max_u2)} |")

    lines.extend(["", "## 2. 支座反力对照", "", "| 坐标 (x,y) | Framework RF1 | Abaqus RF1 | |ΔRF1| | Framework RF2 | Abaqus RF2 | |ΔRF2| |", "|---|---:|---:|---:|---:|---:|---:|"])
    for node_id in sorted(int(k) for k in fw_reactions):
        coord = node_coords[node_id]
        fw = fw_reactions[str(node_id)]
        abq = abq_reactions[str(node_id)]
        lines.append(
            f"| ({coord[0]:.1f}, {coord[1]:.1f}) | {fw['rx']:.2f} | {abq['rx']:.2f} | {abs(fw['rx'] - abq['rx']):.2f} | "
            f"{fw['ry']:.2f} | {abq['ry']:.2f} | {abs(fw['ry'] - abq['ry']):.2f} |"
        )

    lines.extend(["", "## 3. 节点位移对照（按 |U1| 取前10）", "", "| 坐标 (x,y) | Framework U1 | Abaqus U1 | |ΔU1|/U1 | Framework U2 | Abaqus U2 | |ΔU2|/U2 |", "|---|---:|---:|---:|---:|---:|---:|"])
    for node_id_text, fw in sorted(fw_nodes.items(), key=lambda item: abs(item[1]["ux"]), reverse=True)[:10]:
        node_id = int(node_id_text)
        coord = node_coords[node_id]
        abq = abq_nodes[node_id_text]
        lines.append(
            f"| ({coord[0]:.1f}, {coord[1]:.1f}) | {fw['ux']:.9f} | {abq['ux']:.9f} | {_pct(abs(fw['ux'] - abq['ux']), abq['ux'])} | "
            f"{fw['uy']:.9f} | {abq['uy']:.9f} | {_pct(abs(fw['uy'] - abq['uy']), abq['uy'])} |"
        )

    lines.extend(["", "## 4. 单元轴力对照（主受力构件，按 |N| 取前10）", "", "| 单元 | 坐标 | Framework N | Abaqus N | |ΔN|/N |", "|---|---|---:|---:|---:|"])
    rows = []
    for member_id_text, fw in fw_elements.items():
        abq = abq_elements.get(member_id_text)
        if not abq:
            continue
        force_scale = max(abs(fw.get("axial_force", 0.0)), abs(abq.get("axial_force", 0.0)))
        if force_scale < MAIN_FORCE_THRESHOLD:
            continue
        rows.append((force_scale, int(member_id_text), fw, abq))
    for _, member_id, fw, abq in sorted(rows, reverse=True)[:10]:
        member = _member_by_id(member_id)
        c1 = node_coords[int(member["node1"])]
        c2 = node_coords[int(member["node2"])]
        fw_n = fw["axial_force"]
        abq_n = abq["axial_force"]
        lines.append(
            f"| {member_id} | ({c1[0]:.1f},{c1[1]:.1f})-({c2[0]:.1f},{c2[1]:.1f}) | {fw_n:.2f} | {abq_n:.2f} | {_pct(abs(fw_n - abq_n), max(abs(fw_n), abs(abq_n)))} |"
        )

    u1_errors, u2_errors = [], []
    for node_id_text, fw in fw_nodes.items():
        abq = abq_nodes[node_id_text]
        if abs(abq["ux"]) > 1e-10:
            u1_errors.append(abs(fw["ux"] - abq["ux"]) / abs(abq["ux"]) * 100.0)
        if abs(abq["uy"]) > 1e-10:
            u2_errors.append(abs(fw["uy"] - abq["uy"]) / abs(abq["uy"]) * 100.0)
    n_errors = [abs(fw["axial_force"] - abq["axial_force"]) / max(abs(fw["axial_force"]), abs(abq["axial_force"])) * 100.0 for _, _, fw, abq in rows]

    lines.extend(["", "## 5. 误差统计", ""])
    lines.append(f"**U1 位移相对误差**: 平均={sum(u1_errors)/len(u1_errors):.4f}%, 最大={max(u1_errors):.4f}%")
    lines.append("")
    lines.append(f"**U2 位移相对误差**: 平均={sum(u2_errors)/len(u2_errors):.4f}%, 最大={max(u2_errors):.4f}%")
    lines.append("")
    lines.append(f"**主受力构件轴力相对误差**: 平均={sum(n_errors)/len(n_errors):.4f}%, 最大={max(n_errors):.4f}%")
    lines.extend(["", "## 6. 结论", "", "1. 位移和支座反力使用直接物理量对比，口径稳定。", "2. 内力主指标采用主受力构件轴力，避免 Abaqus `SM` 输出位置和分量定义导致的弯矩口径偏差。", "3. 小轴力构件的相对误差容易被分母放大，应结合绝对误差或过滤阈值判断。"])
    return "\n".join(lines) + "\n"


def _member_by_id(member_id: int):
    model = read_json(validation_root() / "case11_complex_frame" / "completed_model.json")
    for member in model.get("members") or model.get("elements") or []:
        if int(member["id"]) == member_id:
            return member
    raise KeyError(member_id)


def _pct(abs_error: float, denominator: float) -> str:
    if abs(denominator) <= 1e-12:
        return "0.0000%"
    return f"{abs_error / abs(denominator) * 100.0:.4f}%"


if __name__ == "__main__":
    main()
