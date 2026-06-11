from __future__ import annotations

import json
import math
import os
from pathlib import Path

from odbAccess import openOdb


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
INP_DIR = ROOT / "abaqus_inp"

E = 3.0e10
A = 0.30
I = 8.0e-3


def read_json(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def frame_local_stiffness(e, area, inertia, length):
    ea_l = e * area / length
    ei = e * inertia
    return [
        [ea_l, 0, 0, -ea_l, 0, 0],
        [0, 12 * ei / length**3, 6 * ei / length**2, 0, -12 * ei / length**3, 6 * ei / length**2],
        [0, 6 * ei / length**2, 4 * ei / length, 0, -6 * ei / length**2, 2 * ei / length],
        [-ea_l, 0, 0, ea_l, 0, 0],
        [0, -12 * ei / length**3, -6 * ei / length**2, 0, 12 * ei / length**3, -6 * ei / length**2],
        [0, 6 * ei / length**2, 2 * ei / length, 0, -6 * ei / length**2, 4 * ei / length],
    ]


def frame_transform(c, s):
    return [
        [c, s, 0, 0, 0, 0],
        [-s, c, 0, 0, 0, 0],
        [0, 0, 1, 0, 0, 0],
        [0, 0, 0, c, s, 0],
        [0, 0, 0, -s, c, 0],
        [0, 0, 0, 0, 0, 1],
    ]


def mat_vec(mat, vec):
    return [sum(row[i] * vec[i] for i in range(len(vec))) for row in mat]


def data_components(data):
    if isinstance(data, (float, int)):
        return [float(data)]
    return [float(item) for item in list(data)]


def last_frame(odb):
    step = list(odb.steps.values())[-1]
    return step.frames[-1]


def instance_from_odb(odb):
    return list(odb.rootAssembly.instances.values())[0]


def derive_end_forces(element, displacements, node_coords):
    n1, n2 = element.connectivity[0], element.connectivity[1]
    x1, y1 = node_coords[n1]
    x2, y2 = node_coords[n2]
    dx = x2 - x1
    dy = y2 - y1
    length = math.hypot(dx, dy)
    c = dx / length
    s = dy / length
    u1 = displacements[n1]
    u2 = displacements[n2]
    ue = [u1["ux"], u1["uy"], u1["theta"], u2["ux"], u2["uy"], u2["theta"]]
    local_u = mat_vec(frame_transform(c, s), ue)
    end_forces = mat_vec(frame_local_stiffness(E, A, I, length), local_u)
    return {
        "n_i": end_forces[0],
        "v_i": end_forces[1],
        "m_i": end_forces[2],
        "n_j": end_forces[3],
        "v_j": end_forces[4],
        "m_j": end_forces[5],
    }


def extract_case(case):
    odb_path = INP_DIR / f"{case['job_name']}.odb"
    if not odb_path.exists():
        return {"case": case["name"], "status": "missing_odb", "odb_path": str(odb_path)}
    odb = openOdb(path=str(odb_path))
    try:
        frame = last_frame(odb)
        inst = instance_from_odb(odb)
        node_coords = {node.label: (float(node.coordinates[0]), float(node.coordinates[1])) for node in inst.nodes}
        tip_label = max(node_coords)
        fixed_label = min(node_coords)

        rotations = {}
        rotation_field = "UR3" if "UR3" in frame.fieldOutputs else "UR" if "UR" in frame.fieldOutputs else None
        if rotation_field:
            for value in frame.fieldOutputs[rotation_field].values:
                rotations[value.nodeLabel] = data_components(value.data)[-1]

        displacements = {}
        for value in frame.fieldOutputs["U"].values:
            data = data_components(value.data)
            displacements[value.nodeLabel] = {
                "ux": float(data[0]),
                "uy": float(data[1]),
                "theta": rotations.get(value.nodeLabel, float(data[2]) if len(data) > 2 else 0.0),
            }

        reaction_moments = {}
        reaction_moment_field = "RM3" if "RM3" in frame.fieldOutputs else "RM" if "RM" in frame.fieldOutputs else None
        if reaction_moment_field:
            for value in frame.fieldOutputs[reaction_moment_field].values:
                reaction_moments[value.nodeLabel] = data_components(value.data)[-1]

        reactions = {}
        if "RF" in frame.fieldOutputs:
            for value in frame.fieldOutputs["RF"].values:
                data = data_components(value.data)
                reactions[value.nodeLabel] = {
                    "rx": float(data[0]),
                    "ry": float(data[1]),
                    "mz": reaction_moments.get(value.nodeLabel, float(data[2]) if len(data) > 2 else 0.0),
                }

        raw_moment = 0.0
        raw_shear = 0.0
        if "SM" in frame.fieldOutputs:
            for value in frame.fieldOutputs["SM"].values:
                data = data_components(value.data)
                if data:
                    raw_moment = max(raw_moment, abs(float(data[0])))
        if "SF" in frame.fieldOutputs:
            for value in frame.fieldOutputs["SF"].values:
                data = data_components(value.data)
                if data:
                    raw_shear = max(raw_shear, abs(float(data[0])))

        first_element = sorted(inst.elements, key=lambda item: item.label)[0]
        end_forces = derive_end_forces(first_element, displacements, node_coords)
        return {
            "case": case["name"],
            "status": "extracted",
            "orientation": case["orientation"],
            "n_elem": case["n_elem"],
            "profile_order": case["profile_order"],
            "profile_dimensions": {"a": case["profile_a"], "b": case["profile_b"]},
            "tip_displacement": displacements[tip_label],
            "fixed_reaction": reactions.get(fixed_label, {"rx": 0.0, "ry": 0.0, "mz": 0.0}),
            "first_element_end_forces": end_forces,
            "derived_end_forces": {
                "axial_force": max(abs(end_forces["n_i"]), abs(end_forces["n_j"])),
                "shear": max(abs(end_forces["v_i"]), abs(end_forces["v_j"])),
                "moment": max(abs(end_forces["m_i"]), abs(end_forces["m_j"])),
            },
            "raw_field_results": {"moment": raw_moment, "axial_or_shear": raw_shear},
        }
    finally:
        odb.close()


def main():
    case_index = read_json(OUT / "abaqus_single_beam_case_index.json")
    cases = [extract_case(case) for case in case_index]
    result = {
        "status": "completed" if all(item.get("status") == "extracted" for item in cases) else "partial",
        "cases": cases,
        "cwd": os.getcwd(),
    }
    (OUT / "abaqus_single_beam_results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(OUT / "abaqus_single_beam_results.json")


if __name__ == "__main__":
    main()
