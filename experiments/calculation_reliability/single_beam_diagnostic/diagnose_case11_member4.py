from __future__ import annotations

import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
CASE11 = ROOT.parent / "complete_model_validation" / "case11_complex_frame"


def read_json(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def local_displacement(member, nodes, result):
    n1 = int(member["node1"])
    n2 = int(member["node2"])
    p1 = nodes[n1]
    p2 = nodes[n2]
    dx = float(p2["x"]) - float(p1["x"])
    dy = float(p2["y"]) - float(p1["y"])
    length = math.hypot(dx, dy)
    c = dx / length
    s = dy / length
    d1 = result["node_displacements"][str(n1)]
    d2 = result["node_displacements"][str(n2)]
    ue = [d1["ux"], d1["uy"], d1["theta"], d2["ux"], d2["uy"], d2["theta"]]
    transform = [
        [c, s, 0, 0, 0, 0],
        [-s, c, 0, 0, 0, 0],
        [0, 0, 1, 0, 0, 0],
        [0, 0, 0, c, s, 0],
        [0, 0, 0, -s, c, 0],
        [0, 0, 0, 0, 0, 1],
    ]
    return [sum(row[i] * ue[i] for i in range(6)) for row in transform], length


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    model = read_json(CASE11 / "completed_model.json")
    framework = read_json(CASE11 / "framework_results.json")
    abaqus = read_json(CASE11 / "abaqus_results.json")

    nodes = {int(node["id"]): node for node in model["nodes"]}
    member = next(item for item in model["members"] if int(item["id"]) == 4)
    section = model["sections"]["groups"][member["section_group"]]
    e = float(model["materials"]["E"])
    inertia = float(section["I"])

    fw_local, length = local_displacement(member, nodes, framework)
    ab_local, _ = local_displacement(member, nodes, abaqus)
    delta = [ab_local[i] - fw_local[i] for i in range(6)]
    ei = e * inertia
    coeff_mi = [0.0, 6 * ei / length**2, 4 * ei / length, 0.0, -6 * ei / length**2, 2 * ei / length]
    coeff_mj = [0.0, 6 * ei / length**2, 2 * ei / length, 0.0, -6 * ei / length**2, 4 * ei / length]
    labels = ["u_i_axial", "v_i_trans", "theta_i", "u_j_axial", "v_j_trans", "theta_j"]
    contrib_mi = {label: coeff_mi[i] * delta[i] for i, label in enumerate(labels)}
    contrib_mj = {label: coeff_mj[i] * delta[i] for i, label in enumerate(labels)}

    result = {
        "case": "case11_complex_frame",
        "member_id": 4,
        "member": member,
        "length": length,
        "EI": ei,
        "framework_local_displacement": dict(zip(labels, fw_local)),
        "abaqus_local_displacement": dict(zip(labels, ab_local)),
        "abaqus_minus_framework_local_displacement": dict(zip(labels, delta)),
        "framework_end_forces": framework["element_results"]["4"]["end_forces"],
        "abaqus_derived_end_forces": abaqus["element_results"]["4"]["end_forces"],
        "delta_mi_from_displacement_components": contrib_mi,
        "delta_mj_from_displacement_components": contrib_mj,
        "delta_mi_total": sum(contrib_mi.values()),
        "delta_mj_total": sum(contrib_mj.values()),
    }
    (OUT / "case11_member4_moment_decomposition.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# Case 11 构件 4 端弯矩误差分解",
        "",
        f"- 构件: {member['node1']}-{member['node2']}，{member['section_group']}",
        f"- 长度: {length:.6g} m",
        f"- EI: {ei:.6g} N m^2",
        f"- Framework m_i: {framework['element_results']['4']['end_forces']['m_i']:.6f} N m",
        f"- Abaqus 位移反算 m_i: {abaqus['element_results']['4']['end_forces']['m_i']:.6f} N m",
        f"- m_i 差值: {sum(contrib_mi.values()):.6f} N m",
        "",
        "| 分量 | Abaqus-Framework 位移差 | 对 m_i 贡献 (N m) | 对 m_j 贡献 (N m) |",
        "|---|---:|---:|---:|",
    ]
    for label in labels:
        lines.append(f"| {label} | {dict(zip(labels, delta))[label]:.9g} | {contrib_mi[label]:.9g} | {contrib_mj[label]:.9g} |")
    mi_total = sum(contrib_mi.values())
    if abs(mi_total) < 1.0:
        conclusion = [
            "构件 4 的端弯矩差异已降至 1 N m 以内，Abaqus 与 Framework 的节点位移和转角在当前 B23+b,h 口径下基本一致。",
            "这说明此前 6.8% 的端弯矩差异主要来自 Abaqus 单元类型与矩形截面输入方向未与本文 Euler-Bernoulli 刚架单元口径对齐。",
        ]
    else:
        conclusion = [
            "构件 4 的端弯矩差异来自 Abaqus 与 Framework 节点位移/转角的差异。表中列出了各局部自由度差异对端弯矩的逐项贡献。",
            "若差异集中在横向位移和转角项，说明端弯矩误差主要由节点转角和横向位移响应差异放大得到。",
        ]
    lines.extend(["", "## 结论", "", *conclusion])
    (OUT / "case11_member4_moment_decomposition.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(OUT / "case11_member4_moment_decomposition.md")


if __name__ == "__main__":
    main()
