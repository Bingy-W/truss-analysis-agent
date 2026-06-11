from __future__ import annotations

import json
import math
import os
import traceback

from abaqus import mdb
from abaqusConstants import *
from odbAccess import openOdb
import mesh
import regionToolset


ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "output")

E = 3.0e10
NU = 0.2
A = 0.30
I = 8.0e-3
L = 3.6
P = 100000.0


def rect_dims(area, inertia):
    h = (12.0 * float(inertia) / float(area)) ** 0.5
    b = float(area) / h
    return h, b


def vertex_region(inst, x, y, tol=1.0e-6):
    verts = inst.vertices.getByBoundingBox(
        xMin=x - tol,
        xMax=x + tol,
        yMin=y - tol,
        yMax=y + tol,
        zMin=-tol,
        zMax=tol,
    )
    if len(verts) == 0:
        raise ValueError("Vertex not found at ({}, {})".format(x, y))
    return regionToolset.Region(vertices=verts)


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


def derive_end_forces(n1, n2, displacements, node_coords):
    x1, y1 = node_coords[n1]
    x2, y2 = node_coords[n2]
    dx = x2 - x1
    dy = y2 - y1
    length = (dx * dx + dy * dy) ** 0.5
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


def create_case_model(case):
    model_name = case["model_name"]
    if model_name in mdb.models.keys():
        del mdb.models[model_name]

    model = mdb.Model(name=model_name)
    sketch = model.ConstrainedSketch(name="beam_sketch", sheetSize=10.0)
    if case["orientation"] == "horizontal":
        sketch.Line(point1=(0.0, 0.0), point2=(L, 0.0))
        fixed_xy = (0.0, 0.0)
        tip_xy = (L, 0.0)
        load = {"cf1": 0.0, "cf2": -P}
    else:
        sketch.Line(point1=(0.0, 0.0), point2=(0.0, L))
        fixed_xy = (0.0, 0.0)
        tip_xy = (0.0, L)
        load = {"cf1": P, "cf2": 0.0}

    part = model.Part(name="BeamPart", dimensionality=TWO_D_PLANAR, type=DEFORMABLE_BODY)
    part.BaseWire(sketch=sketch)

    model.Material(name="Concrete")
    model.materials["Concrete"].Elastic(table=((E, NU),))
    h, b = rect_dims(A, I)
    if case["profile_order"] == "h_b":
        a_dim, b_dim = h, b
    else:
        a_dim, b_dim = b, h
    model.RectangularProfile(name="RectProfile", a=a_dim, b=b_dim)
    model.BeamSection(
        name="BeamSection",
        integration=DURING_ANALYSIS,
        profile="RectProfile",
        material="Concrete",
        poissonRatio=NU,
    )
    region = regionToolset.Region(edges=part.edges)
    part.SectionAssignment(region=region, sectionName="BeamSection")

    assembly = model.rootAssembly
    inst = assembly.Instance(name="BeamInstance", part=part, dependent=ON)

    model.StaticStep(name="Static", previous="Initial")
    if "F-Output-1" in model.fieldOutputRequests.keys():
        model.fieldOutputRequests["F-Output-1"].setValues(variables=("U", "RF", "RM", "SF", "SM"))

    fixed_region = vertex_region(inst, fixed_xy[0], fixed_xy[1])
    tip_region = vertex_region(inst, tip_xy[0], tip_xy[1])
    model.DisplacementBC(name="Fixed", createStepName="Static", region=fixed_region, u1=0.0, u2=0.0, ur3=0.0)
    model.ConcentratedForce(
        name="TipLoad",
        createStepName="Static",
        region=tip_region,
        cf1=load["cf1"],
        cf2=load["cf2"],
        distributionType=UNIFORM,
    )

    part.seedEdgeByNumber(edges=part.edges, number=case["n_elem"])
    elem_type = mesh.ElemType(elemCode=B21, elemLibrary=STANDARD)
    part.setElementType(regions=(part.edges,), elemTypes=(elem_type,))
    part.generateMesh()

    return model


def last_frame(odb):
    step = list(odb.steps.values())[-1]
    return step.frames[-1]


def nearest_node_label(nodes, target):
    tx, ty = target
    best = None
    for node in nodes:
        x = float(node.coordinates[0])
        y = float(node.coordinates[1])
        dist = (x - tx) ** 2 + (y - ty) ** 2
        if best is None or dist < best[0]:
            best = (dist, node.label)
    return best[1]


def extract_case(case):
    odb_path = os.path.join(ROOT, case["job_name"] + ".odb")
    odb = openOdb(path=odb_path)
    try:
        frame = last_frame(odb)
        inst = odb.rootAssembly.instances["BEAMINSTANCE"]
        node_coords = {node.label: (float(node.coordinates[0]), float(node.coordinates[1])) for node in inst.nodes}
        if case["orientation"] == "horizontal":
            fixed_label = nearest_node_label(inst.nodes, (0.0, 0.0))
            tip_label = nearest_node_label(inst.nodes, (L, 0.0))
        else:
            fixed_label = nearest_node_label(inst.nodes, (0.0, 0.0))
            tip_label = nearest_node_label(inst.nodes, (0.0, L))

        rotations = {}
        rotation_field = "UR3" if "UR3" in frame.fieldOutputs else "UR" if "UR" in frame.fieldOutputs else None
        if rotation_field:
            for value in frame.fieldOutputs[rotation_field].values:
                rotations[value.nodeLabel] = float(list(value.data)[-1])

        displacements = {}
        for value in frame.fieldOutputs["U"].values:
            data = list(value.data)
            displacements[value.nodeLabel] = {
                "ux": float(data[0]),
                "uy": float(data[1]),
                "theta": rotations.get(value.nodeLabel, float(data[2]) if len(data) > 2 else 0.0),
            }

        reaction_moments = {}
        reaction_moment_field = "RM3" if "RM3" in frame.fieldOutputs else "RM" if "RM" in frame.fieldOutputs else None
        if reaction_moment_field:
            for value in frame.fieldOutputs[reaction_moment_field].values:
                reaction_moments[value.nodeLabel] = float(list(value.data)[-1])

        reactions = {}
        for value in frame.fieldOutputs["RF"].values:
            data = list(value.data)
            reactions[value.nodeLabel] = {
                "rx": float(data[0]),
                "ry": float(data[1]),
                "mz": reaction_moments.get(value.nodeLabel, float(data[2]) if len(data) > 2 else 0.0),
            }

        raw_moment = 0.0
        raw_shear = 0.0
        if "SM" in frame.fieldOutputs:
            for value in frame.fieldOutputs["SM"].values:
                data = list(value.data)
                if data:
                    raw_moment = max(raw_moment, abs(float(data[0])))
        if "SF" in frame.fieldOutputs:
            for value in frame.fieldOutputs["SF"].values:
                data = list(value.data)
                if data:
                    raw_shear = max(raw_shear, abs(float(data[0])))

        first_element = sorted(inst.elements, key=lambda e: e.label)[0]
        n1, n2 = first_element.connectivity[0], first_element.connectivity[1]
        end_forces = derive_end_forces(n1, n2, displacements, node_coords)
        max_m = max(abs(end_forces["m_i"]), abs(end_forces["m_j"]))
        max_n = max(abs(end_forces["n_i"]), abs(end_forces["n_j"]))
        max_v = max(abs(end_forces["v_i"]), abs(end_forces["v_j"]))

        return {
            "case": case["name"],
            "orientation": case["orientation"],
            "n_elem": case["n_elem"],
            "profile_order": case["profile_order"],
            "profile_dimensions": case["profile_dimensions"],
            "fixed_node_label": fixed_label,
            "tip_node_label": tip_label,
            "tip_displacement": displacements[tip_label],
            "fixed_reaction": reactions.get(fixed_label, {"rx": 0.0, "ry": 0.0, "mz": 0.0}),
            "first_element_nodes": [n1, n2],
            "first_element_end_forces": end_forces,
            "derived_end_forces": {"axial_force": max_n, "shear": max_v, "moment": max_m},
            "raw_field_results": {"moment": raw_moment, "axial_or_shear": raw_shear},
        }
    finally:
        odb.close()


def run_case(case):
    create_case_model(case)
    job = mdb.Job(name=case["job_name"], model=case["model_name"], description="single beam diagnostic")
    job.submit(consistencyChecking=OFF)
    job.waitForCompletion()
    return extract_case(case)


def main():
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    h, b = rect_dims(A, I)
    cases = []
    for orientation in ("horizontal", "vertical"):
        for profile_order in ("h_b", "b_h"):
            for n_elem in (1, 2, 4):
                name = "{}_{}_{}elem".format(orientation, profile_order, n_elem)
                cases.append(
                    {
                        "name": name,
                        "orientation": orientation,
                        "profile_order": profile_order,
                        "profile_dimensions": {"a": h if profile_order == "h_b" else b, "b": b if profile_order == "h_b" else h},
                        "n_elem": n_elem,
                        "model_name": "M_" + name,
                        "job_name": "single_beam_" + name,
                    }
                )

    result = {"status": "completed", "cases": [], "errors": []}
    for case in cases:
        try:
            result["cases"].append(run_case(case))
        except Exception as exc:
            result["errors"].append({"case": case["name"], "error": str(exc), "traceback": traceback.format_exc()})
    if result["errors"]:
        result["status"] = "completed_with_errors"

    out_path = os.path.join(OUT, "abaqus_single_beam_results.json")
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2)
    print(out_path)


if __name__ == "__main__":
    main()
