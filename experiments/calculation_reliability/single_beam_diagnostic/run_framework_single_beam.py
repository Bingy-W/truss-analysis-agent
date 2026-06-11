from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Dict, List

import numpy as np


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"

E = 3.0e10
A = 0.30
I = 8.0e-3
L = 3.6
P = 100000.0


def frame_local_stiffness(e: float, area: float, inertia: float, length: float) -> np.ndarray:
    ea_l = e * area / length
    ei = e * inertia
    return np.array(
        [
            [ea_l, 0, 0, -ea_l, 0, 0],
            [0, 12 * ei / length**3, 6 * ei / length**2, 0, -12 * ei / length**3, 6 * ei / length**2],
            [0, 6 * ei / length**2, 4 * ei / length, 0, -6 * ei / length**2, 2 * ei / length],
            [-ea_l, 0, 0, ea_l, 0, 0],
            [0, -12 * ei / length**3, -6 * ei / length**2, 0, 12 * ei / length**3, -6 * ei / length**2],
            [0, 6 * ei / length**2, 2 * ei / length, 0, -6 * ei / length**2, 4 * ei / length],
        ],
        dtype=float,
    )


def frame_transform(c: float, s: float) -> np.ndarray:
    return np.array(
        [
            [c, s, 0, 0, 0, 0],
            [-s, c, 0, 0, 0, 0],
            [0, 0, 1, 0, 0, 0],
            [0, 0, 0, c, s, 0],
            [0, 0, 0, -s, c, 0],
            [0, 0, 0, 0, 0, 1],
        ],
        dtype=float,
    )


def solve_cantilever(orientation: str, n_elem: int) -> Dict[str, object]:
    if orientation == "horizontal":
        nodes = [(i * L / n_elem, 0.0) for i in range(n_elem + 1)]
        load = {"fx": 0.0, "fy": -P, "mz": 0.0}
        transverse_component = "uy"
        transverse_sign = -1.0
        theta_sign = -1.0
    elif orientation == "vertical":
        nodes = [(0.0, i * L / n_elem) for i in range(n_elem + 1)]
        load = {"fx": P, "fy": 0.0, "mz": 0.0}
        transverse_component = "ux"
        transverse_sign = 1.0
        theta_sign = -1.0
    else:
        raise ValueError(orientation)

    n_dof = 3 * len(nodes)
    k_global = np.zeros((n_dof, n_dof))
    elements = []

    for eid in range(n_elem):
        x1, y1 = nodes[eid]
        x2, y2 = nodes[eid + 1]
        dx = x2 - x1
        dy = y2 - y1
        length = math.hypot(dx, dy)
        c = dx / length
        s = dy / length
        local_k = frame_local_stiffness(E, A, I, length)
        transform = frame_transform(c, s)
        global_k = transform.T @ local_k @ transform
        dofs = [3 * eid, 3 * eid + 1, 3 * eid + 2, 3 * (eid + 1), 3 * (eid + 1) + 1, 3 * (eid + 1) + 2]
        for a, row in enumerate(dofs):
            for b, col in enumerate(dofs):
                k_global[row, col] += global_k[a, b]
        elements.append({"eid": eid + 1, "dofs": dofs, "local_k": local_k, "transform": transform})

    f = np.zeros(n_dof)
    tip = n_elem
    f[3 * tip] = load["fx"]
    f[3 * tip + 1] = load["fy"]
    f[3 * tip + 2] = load["mz"]

    constrained = [0, 1, 2]
    free = [i for i in range(n_dof) if i not in constrained]
    u = np.zeros(n_dof)
    u[free] = np.linalg.solve(k_global[np.ix_(free, free)], f[free])
    residual = k_global @ u - f

    first = elements[0]
    ue0 = u[first["dofs"]]
    end_forces0 = first["local_k"] @ (first["transform"] @ ue0)

    theory_delta = P * L**3 / (3 * E * I)
    theory_theta = P * L**2 / (2 * E * I)
    theory_moment = P * L
    theory_shear = P

    tip_ux = float(u[3 * tip])
    tip_uy = float(u[3 * tip + 1])
    tip_theta = float(u[3 * tip + 2])
    transverse_displacement = tip_uy if transverse_component == "uy" else tip_ux

    return {
        "case": f"{orientation}_{n_elem}elem",
        "orientation": orientation,
        "n_elem": n_elem,
        "E": E,
        "A": A,
        "I": I,
        "L": L,
        "P": P,
        "tip_displacement": {"ux": tip_ux, "uy": tip_uy, "theta": tip_theta},
        "fixed_reaction": {"rx": float(residual[0]), "ry": float(residual[1]), "mz": float(residual[2])},
        "first_element_end_forces": {
            "n_i": float(end_forces0[0]),
            "v_i": float(end_forces0[1]),
            "m_i": float(end_forces0[2]),
            "n_j": float(end_forces0[3]),
            "v_j": float(end_forces0[4]),
            "m_j": float(end_forces0[5]),
        },
        "theory": {
            "transverse_displacement": transverse_sign * theory_delta,
            "theta": theta_sign * theory_theta,
            "fixed_moment_magnitude": theory_moment,
            "fixed_shear_magnitude": theory_shear,
        },
        "errors": {
            "transverse_displacement_abs": abs(transverse_displacement - transverse_sign * theory_delta),
            "transverse_displacement_rel": abs(transverse_displacement - transverse_sign * theory_delta) / theory_delta,
            "theta_abs": abs(tip_theta - theta_sign * theory_theta),
            "theta_rel": abs(tip_theta - theta_sign * theory_theta) / theory_theta,
            "fixed_moment_magnitude_abs": abs(abs(residual[2]) - theory_moment),
            "fixed_moment_magnitude_rel": abs(abs(residual[2]) - theory_moment) / theory_moment,
        },
    }


def write_outputs(results: List[Dict[str, object]]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "framework_single_beam_results.json").open("w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    rows = []
    for item in results:
        errors = item["errors"]
        tip = item["tip_displacement"]
        reaction = item["fixed_reaction"]
        rows.append(
            {
                "case": item["case"],
                "tip_ux": tip["ux"],
                "tip_uy": tip["uy"],
                "tip_theta": tip["theta"],
                "fixed_rx": reaction["rx"],
                "fixed_ry": reaction["ry"],
                "fixed_mz": reaction["mz"],
                "disp_rel_error": errors["transverse_displacement_rel"],
                "theta_rel_error": errors["theta_rel"],
                "moment_rel_error": errors["fixed_moment_magnitude_rel"],
            }
        )
    with (OUT / "framework_single_beam_results.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    results = []
    for orientation in ["horizontal", "vertical"]:
        for n_elem in [1, 2, 4]:
            results.append(solve_cantilever(orientation, n_elem))
    write_outputs(results)
    print(OUT / "framework_single_beam_results.json")


if __name__ == "__main__":
    main()
