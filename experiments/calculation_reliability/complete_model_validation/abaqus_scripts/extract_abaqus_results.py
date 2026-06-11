"""Extract Abaqus ODB results into JSON files used by the second-layer validation.

Run with Abaqus Python, normally through:
abaqus python abaqus_scripts/extract_abaqus_results.py
"""

from __future__ import annotations

import json
from pathlib import Path

from odbAccess import openOdb


ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "abaqus_work"


def _write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _read_json(path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _last_frame(odb):
    step = list(odb.steps.values())[-1]
    if len(step.frames) == 0:
        raise RuntimeError("ODB step has no frames; analysis did not complete successfully")
    return step.frames[-1]


def _last_component(data):
    try:
        values = list(data)
    except TypeError:
        return float(data)
    return float(values[-1]) if values else 0.0


def extract_truss():
    odb_path = WORK / "Truss_10span_4level_Analysis.odb"
    odb = openOdb(path=str(odb_path))
    try:
        frame = _last_frame(odb)
        result = {
            "case_name": "case4_complex_truss",
            "status": "extracted",
            "source_odb": str(odb_path),
            "node_displacements": {},
            "support_reactions": {},
            "element_results": {},
        }
        for value in frame.fieldOutputs["U"].values:
            result["node_displacements"][str(value.nodeLabel)] = {
                "ux": float(value.data[0]),
                "uy": float(value.data[1]),
            }
        for value in frame.fieldOutputs["RF"].values:
            rx = float(value.data[0])
            ry = float(value.data[1])
            if abs(rx) > 1e-8 or abs(ry) > 1e-8:
                result["support_reactions"][str(value.nodeLabel)] = {"rx": rx, "ry": ry}
        if "SF" in frame.fieldOutputs:
            for value in frame.fieldOutputs["SF"].values:
                result["element_results"][str(value.elementLabel)] = {"axial_force": float(value.data[0])}
        if not result["element_results"]:
            model = _read_json(ROOT / "case4_complex_truss" / "completed_model.json")
            nodes = {int(node["id"]): node for node in model["nodes"]}
            displacements = result["node_displacements"]
            e = float(model["materials"]["E"])
            area = float(model["sections"]["A"])
            for member in model["members"]:
                n1 = int(member["node1"])
                n2 = int(member["node2"])
                p1 = nodes[n1]
                p2 = nodes[n2]
                dx = float(p2["x"]) - float(p1["x"])
                dy = float(p2["y"]) - float(p1["y"])
                length = (dx * dx + dy * dy) ** 0.5
                c = dx / length
                s = dy / length
                u1 = displacements[str(n1)]
                u2 = displacements[str(n2)]
                axial_extension = c * (u2["ux"] - u1["ux"]) + s * (u2["uy"] - u1["uy"])
                result["element_results"][str(member["id"])] = {
                    "axial_force": float(e * area / length * axial_extension),
                    "source": "derived_from_abaqus_nodal_displacements",
                }
        _write_json(ROOT / "case4_complex_truss" / "abaqus_results.json", result)
    finally:
        odb.close()


def extract_frame():
    odb_path = WORK / "Frame_8story_4bay_Analysis.odb"
    odb = openOdb(path=str(odb_path))
    try:
        frame = _last_frame(odb)
        result = {
            "case_name": "case11_complex_frame",
            "status": "extracted",
            "source_odb": str(odb_path),
            "node_displacements": {},
            "support_reactions": {},
            "element_results": {},
        }
        rotations = {}
        rotation_field = "UR3" if "UR3" in frame.fieldOutputs else "UR" if "UR" in frame.fieldOutputs else None
        if rotation_field:
            for value in frame.fieldOutputs[rotation_field].values:
                rotations[value.nodeLabel] = _last_component(value.data)
        for value in frame.fieldOutputs["U"].values:
            data = list(value.data)
            result["node_displacements"][str(value.nodeLabel)] = {
                "ux": float(data[0]),
                "uy": float(data[1]),
                "theta": rotations.get(value.nodeLabel, float(data[2]) if len(data) > 2 else 0.0),
            }
        reaction_moments = {}
        reaction_moment_field = "RM3" if "RM3" in frame.fieldOutputs else "RM" if "RM" in frame.fieldOutputs else None
        if reaction_moment_field:
            for value in frame.fieldOutputs[reaction_moment_field].values:
                reaction_moments[value.nodeLabel] = _last_component(value.data)
        for value in frame.fieldOutputs["RF"].values:
            data = list(value.data)
            rx = float(data[0])
            ry = float(data[1])
            mz = reaction_moments.get(value.nodeLabel, float(data[2]) if len(data) > 2 else 0.0)
            if abs(rx) > 1e-8 or abs(ry) > 1e-8 or abs(mz) > 1e-8:
                result["support_reactions"][str(value.nodeLabel)] = {"rx": rx, "ry": ry, "mz": mz}

        raw_field_results = {}
        moment_by_element = {}
        if "SM" in frame.fieldOutputs:
            for value in frame.fieldOutputs["SM"].values:
                data = list(value.data)
                if data:
                    current = moment_by_element.setdefault(str(value.elementLabel), [])
                    current.append(
                        {
                            "node_label": getattr(value, "nodeLabel", None),
                            "position": str(getattr(value, "position", "")),
                            "sm1": float(data[0]),
                            "sm2": float(data[1]) if len(data) > 1 else 0.0,
                            "sm3": float(data[2]) if len(data) > 2 else 0.0,
                        }
                    )
        axial_by_element = {}
        if "SF" in frame.fieldOutputs:
            for value in frame.fieldOutputs["SF"].values:
                data = list(value.data)
                if data:
                    current = axial_by_element.setdefault(str(value.elementLabel), [])
                    current.append(
                        {
                            "node_label": getattr(value, "nodeLabel", None),
                            "position": str(getattr(value, "position", "")),
                            "sf1": float(data[0]),
                            "sf2": float(data[1]) if len(data) > 1 else 0.0,
                            "sf3": float(data[2]) if len(data) > 2 else 0.0,
                        }
                    )
        for element_id in sorted(set(moment_by_element) | set(axial_by_element), key=lambda x: int(x)):
            sm_values = moment_by_element.get(element_id, [])
            sf_values = axial_by_element.get(element_id, [])
            raw_field_results[element_id] = {
                "moment": max([abs(item["sm1"]) for item in sm_values] or [0.0]),
                "axial_force": max([abs(item["sf1"]) for item in sf_values] or [0.0]),
                "sm_values": sm_values,
                "sf_values": sf_values,
            }
        result["raw_field_element_results"] = raw_field_results
        result["element_results"] = _derive_frame_end_forces_from_abaqus_displacements(
            ROOT / "case11_complex_frame" / "completed_model.json",
            result["node_displacements"],
        )
        _write_json(ROOT / "case11_complex_frame" / "abaqus_results.json", result)
    finally:
        odb.close()


def _derive_frame_end_forces_from_abaqus_displacements(model_path, displacements):
    model = _read_json(model_path)
    nodes = {int(node["id"]): node for node in model["nodes"]}
    sections = model["sections"].get("groups") or model["sections"]
    e = float(model["materials"]["E"])
    element_results = {}
    for member in model.get("members") or model.get("elements") or []:
        member_id = int(member["id"])
        n1 = int(member["node1"])
        n2 = int(member["node2"])
        p1 = nodes[n1]
        p2 = nodes[n2]
        dx = float(p2["x"]) - float(p1["x"])
        dy = float(p2["y"]) - float(p1["y"])
        length = (dx * dx + dy * dy) ** 0.5
        c = dx / length
        s = dy / length
        section = sections[member["section_group"]]
        area = float(section["A"])
        inertia = float(section["I"])

        u1 = displacements[str(n1)]
        u2 = displacements[str(n2)]
        ue = [
            float(u1.get("ux", 0.0)),
            float(u1.get("uy", 0.0)),
            float(u1.get("theta", 0.0)),
            float(u2.get("ux", 0.0)),
            float(u2.get("uy", 0.0)),
            float(u2.get("theta", 0.0)),
        ]
        local_u = _mat_vec(_frame_transform(c, s), ue)
        end_forces = _mat_vec(_frame_local_stiffness(e, area, inertia, length), local_u)
        element_results[str(member_id)] = {
            "axial_force": max(abs(end_forces[0]), abs(end_forces[3])),
            "moment": max(abs(end_forces[2]), abs(end_forces[5])),
            "end_forces": {
                "n_i": end_forces[0],
                "v_i": end_forces[1],
                "m_i": end_forces[2],
                "n_j": end_forces[3],
                "v_j": end_forces[4],
                "m_j": end_forces[5],
            },
            "source": "derived_from_abaqus_nodal_displacements",
        }
    return element_results


def _frame_local_stiffness(e, area, inertia, length):
    ea_l = e * area / length
    ei = e * inertia
    return [
        [ea_l, 0.0, 0.0, -ea_l, 0.0, 0.0],
        [0.0, 12.0 * ei / length**3, 6.0 * ei / length**2, 0.0, -12.0 * ei / length**3, 6.0 * ei / length**2],
        [0.0, 6.0 * ei / length**2, 4.0 * ei / length, 0.0, -6.0 * ei / length**2, 2.0 * ei / length],
        [-ea_l, 0.0, 0.0, ea_l, 0.0, 0.0],
        [0.0, -12.0 * ei / length**3, -6.0 * ei / length**2, 0.0, 12.0 * ei / length**3, -6.0 * ei / length**2],
        [0.0, 6.0 * ei / length**2, 2.0 * ei / length, 0.0, -6.0 * ei / length**2, 4.0 * ei / length],
    ]


def _frame_transform(c, s):
    return [
        [c, s, 0.0, 0.0, 0.0, 0.0],
        [-s, c, 0.0, 0.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, c, s, 0.0],
        [0.0, 0.0, 0.0, -s, c, 0.0],
        [0.0, 0.0, 0.0, 0.0, 0.0, 1.0],
    ]


def _mat_vec(matrix, vector):
    return [
        float(sum(float(value) * float(vector[index]) for index, value in enumerate(row)))
        for row in matrix
    ]


if __name__ == "__main__":
    if (WORK / "Truss_10span_4level_Analysis.odb").exists():
        try:
            extract_truss()
        except Exception as exc:
            _write_json(
                ROOT / "case4_complex_truss" / "abaqus_results.json",
                {
                    "case_name": "case4_complex_truss",
                    "status": "extract_failed",
                    "reason": str(exc),
                    "source_odb": str(WORK / "Truss_10span_4level_Analysis.odb"),
                },
            )
    if (WORK / "Frame_8story_4bay_Analysis.odb").exists():
        try:
            extract_frame()
        except Exception as exc:
            _write_json(
                ROOT / "case11_complex_frame" / "abaqus_results.json",
                {
                    "case_name": "case11_complex_frame",
                    "status": "extract_failed",
                    "reason": str(exc),
                    "source_odb": str(WORK / "Frame_8story_4bay_Analysis.odb"),
                },
            )
