from __future__ import annotations

import csv
import json
import re
from pathlib import Path

from odbAccess import openOdb


ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "abaqus_work"
CASE_DIR = ROOT / "case11_complex_frame"
ODB_PATH = WORK / "Frame_8story_4bay_Analysis.odb"


def _read_json(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _write_json(path: Path, data):
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _last_frame(odb):
    step = list(odb.steps.values())[-1]
    return step.frames[-1]


def _components(value):
    try:
        return [float(item) for item in value.data]
    except TypeError:
        return [float(value.data)]


def _section_point(value):
    section_point = getattr(value, "sectionPoint", None)
    if section_point is None:
        return ""
    return str(section_point)


def _node_label(value):
    return getattr(value, "nodeLabel", None)


def _position(value):
    return str(getattr(value, "position", ""))


def _member_lookup():
    model = _read_json(CASE_DIR / "completed_model.json")
    nodes = {int(node["id"]): node for node in model["nodes"]}
    members = {}
    for member in model.get("members") or model.get("elements") or []:
        n1 = nodes[int(member["node1"])]
        n2 = nodes[int(member["node2"])]
        members[int(member["id"])] = {
            "node1": int(member["node1"]),
            "node2": int(member["node2"]),
            "section_group": member.get("section_group", ""),
            "coord": "(%.1f,%.1f)-(%.1f,%.1f)"
            % (float(n1["x"]), float(n1["y"]), float(n2["x"]), float(n2["y"])),
        }
    return members


def _collect_field(frame, field_name, members):
    field = frame.fieldOutputs[field_name]
    rows = []
    component_count = 0
    for value in field.values:
        element_id = int(value.elementLabel)
        comps = _components(value)
        component_count = max(component_count, len(comps))
        member = members.get(element_id, {})
        row = {
            "field": field_name,
            "element_id": element_id,
            "node_label": _node_label(value),
            "position": _position(value),
            "section_point": _section_point(value),
            "section_group": member.get("section_group", ""),
            "coord": member.get("coord", ""),
        }
        for index, component in enumerate(comps, start=1):
            row[f"c{index}"] = component
        row["max_abs_component"] = max((abs(component) for component in comps), default=0.0)
        rows.append(row)
    return rows, component_count


def _field_summary(rows):
    if not rows:
        return {}
    best = max(rows, key=lambda row: abs(float(row["max_abs_component"])))
    components = [key for key in best if re.fullmatch(r"c\d+", key)]
    max_component = max(components, key=lambda key: abs(float(best[key]))) if components else None
    return {
        "value_count": len(rows),
        "max_abs_value": float(best["max_abs_component"]),
        "max_abs_component": max_component,
        "max_abs_row": best,
    }


def main():
    members = _member_lookup()
    odb = openOdb(path=str(ODB_PATH), readOnly=True)
    try:
        frame = _last_frame(odb)
        missing = [field for field in ("S", "E") if field not in frame.fieldOutputs]
        if missing:
            raise RuntimeError("Missing field outputs: %s" % ", ".join(missing))
        stress_rows, stress_component_count = _collect_field(frame, "S", members)
        strain_rows, strain_component_count = _collect_field(frame, "E", members)
    finally:
        odb.close()

    all_rows = stress_rows + strain_rows
    csv_path = CASE_DIR / "abaqus_true_stress_strain.csv"
    fieldnames = [
        "field",
        "element_id",
        "node_label",
        "position",
        "section_point",
        "section_group",
        "coord",
    ]
    for index in range(1, max(stress_component_count, strain_component_count) + 1):
        fieldnames.append(f"c{index}")
    fieldnames.append("max_abs_component")
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in all_rows:
            writer.writerow(row)

    summary = {
        "case_name": "case11_complex_frame",
        "source_odb": str(ODB_PATH),
        "stress_field": "S",
        "strain_field": "E",
        "position_note": "Values are Abaqus beam field outputs at requested element output position=NODES and section points.",
        "component_note": "Components are written as c1, c2, ... exactly in Abaqus data order for this beam output.",
        "stress_summary": _field_summary(stress_rows),
        "strain_summary": _field_summary(strain_rows),
        "csv_path": str(csv_path),
    }
    json_path = CASE_DIR / "abaqus_true_stress_strain_summary.json"
    _write_json(json_path, summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
