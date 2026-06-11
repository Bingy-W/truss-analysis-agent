from __future__ import annotations

import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "abaqus_work"


def read_json(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _members(model):
    return model.get("members") or model.get("elements") or []


def _rect_dims_from_area_inertia(area, inertia):
    h = math.sqrt(12.0 * float(inertia) / float(area))
    b = float(area) / h
    return h, b


def export_truss():
    model = read_json(ROOT / "case4_complex_truss" / "completed_model.json")
    out = WORK / "Truss_10span_4level_Analysis.inp"
    WORK.mkdir(parents=True, exist_ok=True)
    lines = [
        "*Heading",
        "** Case 4 completed model exported from first-layer parsed_problem",
        "*Preprint, echo=NO, model=NO, history=NO, contact=NO",
        "*Node",
    ]
    for node in sorted(model["nodes"], key=lambda item: int(item["id"])):
        lines.append(f"{int(node['id'])}, {float(node['x']):.12g}, {float(node['y']):.12g}, 0.")
    lines.append("*Element, type=T2D2, elset=ALL_TRUSS")
    for member in sorted(_members(model), key=lambda item: int(item["id"])):
        lines.append(f"{int(member['id'])}, {int(member['node1'])}, {int(member['node2'])}")
    lines.extend(
        [
            "*Material, name=Steel",
            "*Elastic",
            f"{float(model['materials']['E']):.12g}, 0.3",
            "*Solid Section, elset=ALL_TRUSS, material=Steel",
            f"{float(model['sections']['A']):.12g}",
            "*Step, name=Static, nlgeom=NO",
            "*Static",
            "1., 1., 1e-05, 1.",
            "*Boundary",
        ]
    )
    for support in model["supports"]:
        node_id = int(support["node_id"])
        constraints = support.get("constraints", [])
        if "ux" in constraints:
            lines.append(f"{node_id}, 1, 1, 0.")
        if "uy" in constraints:
            lines.append(f"{node_id}, 2, 2, 0.")
    lines.append("*Cload")
    for load in model["loads"]:
        node_id = int(load["node_id"])
        fx = float(load.get("fx", 0.0))
        fy = float(load.get("fy", 0.0))
        if fx:
            lines.append(f"{node_id}, 1, {fx:.12g}")
        if fy:
            lines.append(f"{node_id}, 2, {fy:.12g}")
    lines.extend(
        [
            "*Output, field",
            "*Node Output",
            "U, RF",
            "*Element Output",
            "SF",
            "*End Step",
            "",
        ]
    )
    out.write_text("\n".join(lines), encoding="utf-8")
    print(out)


def export_frame():
    model = read_json(ROOT / "case11_complex_frame" / "completed_model.json")
    out = WORK / "Frame_8story_4bay_Analysis.inp"
    WORK.mkdir(parents=True, exist_ok=True)
    sections = model["sections"].get("groups") or model["sections"]
    groups = {"lower_columns": [], "upper_columns": [], "beams": []}
    for member in sorted(_members(model), key=lambda item: int(item["id"])):
        groups[member["section_group"]].append(int(member["id"]))

    lines = [
        "*Heading",
        "** Case 11 completed model exported from first-layer parsed_problem",
        "*Preprint, echo=NO, model=NO, history=NO, contact=NO",
        "*Node",
    ]
    for node in sorted(model["nodes"], key=lambda item: int(item["id"])):
        lines.append(f"{int(node['id'])}, {float(node['x']):.12g}, {float(node['y']):.12g}, 0.")
    lines.append("*Element, type=B23")
    for member in sorted(_members(model), key=lambda item: int(item["id"])):
        lines.append(f"{int(member['id'])}, {int(member['node1'])}, {int(member['node2'])}")
    for group, ids in groups.items():
        lines.append(f"*Elset, elset={group}")
        lines.extend(_wrap_ids(ids))
    lines.extend(
        [
            "*Material, name=Concrete",
            "*Elastic",
            f"{float(model['materials']['E']):.12g}, 0.2",
        ]
    )
    for group in ["lower_columns", "upper_columns", "beams"]:
        h, b = _rect_dims_from_area_inertia(sections[group]["A"], sections[group]["I"])
        lines.extend(
            [
                f"*Beam Section, elset={group}, material=Concrete, section=RECT",
                f"{b:.12g}, {h:.12g}",
                "0., 0., -1.",
            ]
        )
    lines.extend(["*Step, name=Static, nlgeom=NO", "*Static", "1., 1., 1e-05, 1.", "*Boundary"])
    for support in model["supports"]:
        node_id = int(support["node_id"])
        constraints = support.get("constraints", [])
        if "ux" in constraints:
            lines.append(f"{node_id}, 1, 1, 0.")
        if "uy" in constraints:
            lines.append(f"{node_id}, 2, 2, 0.")
        if "theta" in constraints:
            lines.append(f"{node_id}, 6, 6, 0.")
    lines.append("*Cload")
    for load in model["loads"]:
        node_id = int(load["node_id"])
        fx = float(load.get("fx", 0.0))
        fy = float(load.get("fy", 0.0))
        mz = float(load.get("mz", load.get("moment", 0.0)))
        if fx:
            lines.append(f"{node_id}, 1, {fx:.12g}")
        if fy:
            lines.append(f"{node_id}, 2, {fy:.12g}")
        if mz:
            lines.append(f"{node_id}, 6, {mz:.12g}")
    lines.extend(
        [
            "*Output, field",
            "*Node Output",
            "U, UR, RF, RM",
            "*Element Output, position=NODES",
            "SF, SM, S, E",
            "*End Step",
            "",
        ]
    )
    out.write_text("\n".join(lines), encoding="utf-8")
    print(out)


def _wrap_ids(ids):
    lines = []
    for start in range(0, len(ids), 16):
        lines.append(", ".join(str(item) for item in ids[start : start + 16]))
    return lines


if __name__ == "__main__":
    export_truss()
    export_frame()
