from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
INP_DIR = ROOT / "abaqus_inp"
OUT = ROOT / "output"

E = 3.0e10
NU = 0.2
A = 0.30
I = 8.0e-3
L = 3.6
P = 100000.0


def rect_dims(area: float, inertia: float) -> tuple[float, float]:
    h = (12.0 * inertia / area) ** 0.5
    b = area / h
    return h, b


def case_definitions() -> list[dict]:
    h, b = rect_dims(A, I)
    cases = []
    for orientation in ("horizontal", "vertical"):
        for profile_order in ("h_b", "b_h"):
            for n_elem in (1, 2, 4):
                name = f"{orientation}_{profile_order}_{n_elem}elem"
                cases.append(
                    {
                        "name": name,
                        "orientation": orientation,
                        "profile_order": profile_order,
                        "n_elem": n_elem,
                        "profile_a": h if profile_order == "h_b" else b,
                        "profile_b": b if profile_order == "h_b" else h,
                        "job_name": f"single_beam_{name}",
                    }
                )
    return cases


def write_case(case: dict) -> Path:
    n_elem = int(case["n_elem"])
    node_lines = []
    elem_lines = []
    if case["orientation"] == "horizontal":
        for i in range(n_elem + 1):
            node_lines.append(f"{i + 1}, {i * L / n_elem:.12g}, 0., 0.")
        tip_node = n_elem + 1
        cload = [f"{tip_node}, 2, {-P:.12g}"]
    else:
        for i in range(n_elem + 1):
            node_lines.append(f"{i + 1}, 0., {i * L / n_elem:.12g}, 0.")
        tip_node = n_elem + 1
        cload = [f"{tip_node}, 1, {P:.12g}"]

    for eid in range(1, n_elem + 1):
        elem_lines.append(f"{eid}, {eid}, {eid + 1}")

    lines = [
        "*Heading",
        f"Single beam diagnostic: {case['name']}",
        "*Node",
        *node_lines,
        "*Element, type=B21",
        *elem_lines,
        "*Elset, elset=beam_all, generate",
        f"1, {n_elem}, 1",
        "*Material, name=Concrete",
        "*Elastic",
        f"{E:.12g}, {NU:.12g}",
        "*Beam Section, elset=beam_all, material=Concrete, section=RECT",
        f"{case['profile_a']:.12g}, {case['profile_b']:.12g}",
        "0., 0., -1.",
        "*Step, name=Static, nlgeom=NO",
        "*Static",
        "1., 1., 1e-05, 1.",
        "*Boundary",
        "1, 1, 1, 0.",
        "1, 2, 2, 0.",
        "1, 6, 6, 0.",
        "*Cload",
        *cload,
        "*Output, field",
        "*Node Output",
        "U, UR, RF, RM",
        "*Element Output, position=NODES",
        "SF, SM",
        "*End Step",
        "",
    ]
    INP_DIR.mkdir(parents=True, exist_ok=True)
    path = INP_DIR / f"{case['job_name']}.inp"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    cases = case_definitions()
    for case in cases:
        case["inp_path"] = str(write_case(case))
    (OUT / "abaqus_single_beam_case_index.json").write_text(json.dumps(cases, indent=2), encoding="utf-8")
    print(OUT / "abaqus_single_beam_case_index.json")


if __name__ == "__main__":
    main()
