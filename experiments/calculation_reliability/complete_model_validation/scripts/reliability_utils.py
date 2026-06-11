from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

import numpy as np


CASES = {
    "case4_complex_truss": {
        "case_id": 4,
        "structure_type": "plane_truss",
        "ground_truth": Path("experiments/input_recognition/interactive_missing_info/case4_complex_truss/ground_truth.json"),
        "sample_prefix": "case4_",
    },
    "case11_complex_frame": {
        "case_id": 11,
        "structure_type": "plane_frame",
        "ground_truth": Path("experiments/input_recognition/interactive_missing_info/case11_complex_frame/ground_truth.json"),
        "sample_prefix": "case11_",
    },
}


LEVEL_ORDER = {"low": 1, "medium": 2, "high": 3}
MODEL_TOL = 1e-9
RESIDUAL_TOL = 1e-5


def validation_root() -> Path:
    return Path(__file__).resolve().parents[1]


def project_root() -> Path:
    return Path(__file__).resolve().parents[4]


def default_input_log() -> Path:
    return (
        project_root()
        / "experiments/input_recognition/interactive_missing_info/run_packages/run_20260519_130045/logs"
        / "complete_and_missing_full_detection_20260519_130045.json"
    )


def read_json(path: Path | str) -> Any:
    path = Path(path)
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(to_jsonable(data), f, ensure_ascii=False, indent=2)


def write_csv(path: Path, rows: Iterable[Dict[str, Any]], fieldnames: List[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({name: row.get(name, "") for name in fieldnames})


def to_jsonable(value: Any) -> Any:
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(v) for v in value]
    return value


def members(model: Dict[str, Any]) -> List[Dict[str, Any]]:
    return list(model.get("members") or model.get("elements") or [])


def structure_type(model: Dict[str, Any]) -> str:
    return model.get("structure_type") or model.get("analysis_model", {}).get("structure_type", "plane_truss")


def dof_labels(model: Dict[str, Any]) -> List[str]:
    return ["ux", "uy"] if structure_type(model) == "plane_truss" else ["ux", "uy", "theta"]


def node_index(model: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], Dict[int, int]]:
    nodes = sorted(model.get("nodes", []), key=lambda item: int(item["id"]))
    return nodes, {int(node["id"]): i for i, node in enumerate(nodes)}


def support_constraints(model: Dict[str, Any]) -> Dict[int, List[str]]:
    out: Dict[int, List[str]] = {}
    labels = dof_labels(model)
    for support in model.get("supports", []):
        node_id = int(support["node_id"])
        constraints = support.get("constraints") or []
        if not constraints:
            support_type = str(support.get("type", "")).lower()
            if support_type == "fixed":
                constraints = labels
            elif support_type == "pinned":
                constraints = ["ux", "uy"]
            elif support_type == "roller":
                constraints = ["uy"]
        out[node_id] = sorted([c for c in constraints if c in labels], key=labels.index)
    return out


def constrained_dofs(model: Dict[str, Any], node_id_to_index: Dict[int, int]) -> List[int]:
    labels = dof_labels(model)
    dof_per_node = len(labels)
    constrained: List[int] = []
    for node_id, constraints in support_constraints(model).items():
        base = node_id_to_index[node_id] * dof_per_node
        constrained.extend(base + labels.index(label) for label in constraints)
    return sorted(set(constrained))


def load_vector(model: Dict[str, Any], node_id_to_index: Dict[int, int]) -> np.ndarray:
    labels = dof_labels(model)
    dof_per_node = len(labels)
    f = np.zeros(len(node_id_to_index) * dof_per_node)
    for item in model.get("loads", []):
        node_id = int(item["node_id"])
        base = node_id_to_index[node_id] * dof_per_node
        f[base] += float(item.get("fx", 0.0))
        f[base + 1] += float(item.get("fy", 0.0))
        if dof_per_node == 3:
            f[base + 2] += float(item.get("mz", item.get("moment", 0.0)))
    return f


def member_properties(model: Dict[str, Any], member: Dict[str, Any]) -> Tuple[float, float, float]:
    material_e = float(model.get("materials", {}).get("E", 0.0))
    sections = model.get("sections", {})
    if "groups" in sections:
        sections = sections["groups"]
    group = member.get("section_group")
    if group and group in sections:
        section = sections[group]
        return material_e, float(section["A"]), float(section.get("I", 0.0))
    if group and group not in sections:
        raise ValueError(f"member {member.get('id')} references unknown section_group {group!r}")
    return material_e, float(sections["A"]), float(sections.get("I", 0.0))


def assemble_system(model: Dict[str, Any]) -> Dict[str, Any]:
    stype = structure_type(model)
    labels = dof_labels(model)
    dof_per_node = len(labels)
    nodes, idx = node_index(model)
    n_dof = len(nodes) * dof_per_node
    k_global = np.zeros((n_dof, n_dof))
    element_data: List[Dict[str, Any]] = []

    node_map = {int(node["id"]): node for node in nodes}
    for member in members(model):
        member_id = int(member["id"])
        n1 = int(member["node1"])
        n2 = int(member["node2"])
        p1 = node_map[n1]
        p2 = node_map[n2]
        dx = float(p2["x"]) - float(p1["x"])
        dy = float(p2["y"]) - float(p1["y"])
        length = math.hypot(dx, dy)
        if length <= 0:
            raise ValueError(f"member {member_id} has zero length")
        c = dx / length
        s = dy / length
        e, area, inertia = member_properties(model, member)
        dofs = _element_dofs(idx, n1, n2, dof_per_node)

        if stype == "plane_truss":
            k_elem = truss_element_stiffness(e, area, length, c, s)
            k_local = None
            transform = None
        else:
            k_local = frame_local_stiffness(e, area, inertia, length)
            transform = frame_transform(c, s)
            k_elem = transform.T @ k_local @ transform

        for a, row in enumerate(dofs):
            for b, col in enumerate(dofs):
                k_global[row, col] += k_elem[a, b]

        element_data.append(
            {
                "member_id": member_id,
                "node1": n1,
                "node2": n2,
                "length": length,
                "c": c,
                "s": s,
                "E": e,
                "A": area,
                "I": inertia,
                "dofs": dofs,
                "k_local": k_local,
                "transform": transform,
            }
        )

    constrained = constrained_dofs(model, idx)
    free = [i for i in range(n_dof) if i not in constrained]
    f_global = load_vector(model, idx)
    return {
        "structure_type": stype,
        "dof_labels": labels,
        "dof_per_node": dof_per_node,
        "nodes": nodes,
        "node_index": idx,
        "elements": element_data,
        "K": k_global,
        "F": f_global,
        "free_dofs": free,
        "constrained_dofs": constrained,
    }


def solve_model(model: Dict[str, Any]) -> Dict[str, Any]:
    assembled = assemble_system(model)
    k = assembled["K"]
    f = assembled["F"]
    free = assembled["free_dofs"]
    constrained = assembled["constrained_dofs"]
    labels = assembled["dof_labels"]
    dof_per_node = assembled["dof_per_node"]

    kff = k[np.ix_(free, free)]
    ff = f[free]
    uf = np.linalg.solve(kff, ff)
    u = np.zeros(k.shape[0])
    u[free] = uf
    residual = k @ u - f
    reactions_full = residual

    node_displacements: Dict[int, Dict[str, float]] = {}
    for node_id, index in assembled["node_index"].items():
        base = index * dof_per_node
        node_displacements[node_id] = {
            label: float(u[base + local]) for local, label in enumerate(labels)
        }

    support_reactions: Dict[int, Dict[str, float]] = {}
    for support in model.get("supports", []):
        node_id = int(support["node_id"])
        base = assembled["node_index"][node_id] * dof_per_node
        support_reactions[node_id] = {
            "rx": float(reactions_full[base]),
            "ry": float(reactions_full[base + 1]),
        }
        if dof_per_node == 3:
            support_reactions[node_id]["mz"] = float(reactions_full[base + 2])

    element_results: Dict[int, Dict[str, Any]] = {}
    for element in assembled["elements"]:
        member_id = int(element["member_id"])
        ue = u[element["dofs"]]
        if assembled["structure_type"] == "plane_truss":
            c = element["c"]
            s = element["s"]
            axial = element["E"] * element["A"] / element["length"] * np.array([-c, -s, c, s]) @ ue
            element_results[member_id] = {"axial_force": float(axial)}
        else:
            local_u = element["transform"] @ ue
            end_forces = element["k_local"] @ local_u
            element_results[member_id] = {
                "axial_force": float(max(abs(end_forces[0]), abs(end_forces[3]))),
                "moment": float(max(abs(end_forces[2]), abs(end_forces[5]))),
                "end_forces": {
                    "n_i": float(end_forces[0]),
                    "v_i": float(end_forces[1]),
                    "m_i": float(end_forces[2]),
                    "n_j": float(end_forces[3]),
                    "v_j": float(end_forces[4]),
                    "m_j": float(end_forces[5]),
                },
            }

    rank = int(np.linalg.matrix_rank(kff))
    reduced_size = int(kff.shape[0])
    stiffness_checks = {
        "global_symmetry_error": float(np.linalg.norm(k - k.T, ord=np.inf)),
        "reduced_rank": rank,
        "reduced_size": reduced_size,
        "condition_number": float(np.linalg.cond(kff)) if rank == reduced_size else float("inf"),
        "free_equation_residual_inf": float(np.linalg.norm(residual[free], ord=np.inf)),
        "constrained_dof_count": len(constrained),
        "free_dof_count": len(free),
    }
    strain_energy = float(0.5 * u @ k @ u)
    external_work = float(0.5 * u @ f)
    stiffness_checks["strain_energy"] = strain_energy
    stiffness_checks["external_work"] = external_work
    stiffness_checks["energy_relative_error"] = float(
        abs(strain_energy - external_work) / max(abs(external_work), 1e-20)
    )

    return {
        "case_structure_type": assembled["structure_type"],
        "node_displacements": node_displacements,
        "support_reactions": support_reactions,
        "element_results": element_results,
        "stiffness_checks": stiffness_checks,
        "raw": {
            "displacement_vector": u,
            "load_vector": f,
            "residual_vector": residual,
        },
    }


def equation_checks(model: Dict[str, Any], results: Dict[str, Any]) -> Dict[str, Any]:
    assembled = assemble_system(model)
    labels = assembled["dof_labels"]
    dof_per_node = assembled["dof_per_node"]
    u = np.zeros(len(assembled["nodes"]) * dof_per_node)
    for node_id, values in results["node_displacements"].items():
        base = assembled["node_index"][int(node_id)] * dof_per_node
        for local, label in enumerate(labels):
            u[base + local] = float(values.get(label, 0.0))

    k = assembled["K"]
    f = assembled["F"]
    residual = k @ u - f
    free = assembled["free_dofs"]
    kff = k[np.ix_(free, free)]
    rank = int(np.linalg.matrix_rank(kff))
    reduced_size = int(kff.shape[0])
    strain_energy = float(0.5 * u @ k @ u)
    external_work = float(0.5 * u @ f)
    checks = {
        "global_symmetry_error": float(np.linalg.norm(k - k.T, ord=np.inf)),
        "reduced_rank": rank,
        "reduced_size": reduced_size,
        "condition_number": float(np.linalg.cond(kff)) if rank == reduced_size else float("inf"),
        "free_equation_residual_inf": float(np.linalg.norm(residual[free], ord=np.inf)),
        "free_equation_residual_l2": float(np.linalg.norm(residual[free])),
        "strain_energy": strain_energy,
        "external_work": external_work,
        "energy_relative_error": float(abs(strain_energy - external_work) / max(abs(external_work), 1e-20)),
    }
    checks["passed"] = (
        checks["global_symmetry_error"] <= 1e-8
        and checks["reduced_rank"] == checks["reduced_size"]
        and math.isfinite(checks["condition_number"])
        and checks["free_equation_residual_inf"] <= RESIDUAL_TOL
        and checks["energy_relative_error"] <= 1e-8
    )
    return checks


def equilibrium_checks(model: Dict[str, Any], results: Dict[str, Any]) -> Dict[str, Any]:
    nodes = {int(node["id"]): node for node in model.get("nodes", [])}
    totals = {"fx": 0.0, "fy": 0.0, "moment": 0.0}
    for load in model.get("loads", []):
        node = nodes[int(load["node_id"])]
        fx = float(load.get("fx", 0.0))
        fy = float(load.get("fy", 0.0))
        mz = float(load.get("mz", load.get("moment", 0.0)))
        totals["fx"] += fx
        totals["fy"] += fy
        totals["moment"] += float(node["x"]) * fy - float(node["y"]) * fx + mz
    for node_id_text, reaction in results.get("support_reactions", {}).items():
        node_id = int(node_id_text)
        node = nodes[node_id]
        rx = float(reaction.get("rx", 0.0))
        ry = float(reaction.get("ry", 0.0))
        mz = float(reaction.get("mz", 0.0))
        totals["fx"] += rx
        totals["fy"] += ry
        totals["moment"] += float(node["x"]) * ry - float(node["y"]) * rx + mz

    max_abs = max(abs(totals["fx"]), abs(totals["fy"]), abs(totals["moment"]))
    return {
        "overall_balance": totals,
        "max_abs_residual": max_abs,
        "tolerance": RESIDUAL_TOL,
        "passed": max_abs <= RESIDUAL_TOL,
    }


def model_consistency(model: Dict[str, Any], ground_truth: Dict[str, Any]) -> Dict[str, Any]:
    checks = {
        "structure_type_match": structure_type(model) == structure_type(ground_truth),
        "node_count_match": len(model.get("nodes", [])) == len(ground_truth.get("nodes", [])),
        "node_coordinates_match": _node_signature(model) == _node_signature(ground_truth),
        "member_count_match": len(members(model)) == len(members(ground_truth)),
        "member_topology_match": _member_signature(model) == _member_signature(ground_truth),
        "support_count_match": len(model.get("supports", [])) == len(ground_truth.get("supports", [])),
        "support_constraints_match": _support_signature(model) == _support_signature(ground_truth),
        "load_count_match": len(model.get("loads", [])) == len(ground_truth.get("loads", [])),
        "load_values_match": _load_signature(model) == _load_signature(ground_truth),
        "material_E_match": _round_float(model.get("materials", {}).get("E")) == _round_float(ground_truth.get("materials", {}).get("E")),
        "section_match": _section_signature(model) == _section_signature(ground_truth),
    }
    checks["overall_acceptance"] = all(checks.values())
    return checks


def canonical_model(model: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "structure_type": structure_type(model),
        "nodes": _node_signature(model),
        "members": _member_signature(model),
        "supports": _support_signature(model),
        "loads": _load_signature(model),
        "materials": {"E": _round_float(model.get("materials", {}).get("E"))},
        "sections": _section_signature(model),
    }


def compare_result_sets(framework: Dict[str, Any], abaqus: Dict[str, Any], case_name: str) -> Dict[str, Any]:
    if abaqus.get("status") == "not_run":
        return {"case": case_name, "status": "skipped", "reason": "abaqus_results.json is a placeholder"}

    rows = []
    metrics: Dict[str, Any] = {"case": case_name, "status": "compared"}
    disp_metrics = _compare_vector_maps(
        framework.get("node_displacements", {}),
        abaqus.get("node_displacements", {}),
        ["ux", "uy", "theta"],
        "displacement",
    )
    reaction_metrics = _compare_vector_maps(
        framework.get("support_reactions", {}),
        abaqus.get("support_reactions", {}),
        ["rx", "ry", "mz"],
        "reaction",
    )
    field = "axial_force"
    element_metrics = _compare_scalar_maps(
        framework.get("element_results", {}),
        abaqus.get("element_results", {}),
        field,
        "element_" + field,
    )
    for item in [disp_metrics, reaction_metrics, element_metrics]:
        metrics.update(item["metrics"])
        rows.extend(item["rows"])
    metrics["rows"] = rows
    if case_name == "case11_complex_frame":
        metrics.update(_frame_main_axial_metrics(framework, abaqus))
        metrics.update(_frame_component_displacement_metrics(framework, abaqus))
    return metrics


def truss_element_stiffness(e: float, area: float, length: float, c: float, s: float) -> np.ndarray:
    return e * area / length * np.array(
        [[c * c, c * s, -c * c, -c * s], [c * s, s * s, -c * s, -s * s], [-c * c, -c * s, c * c, c * s], [-c * s, -s * s, c * s, s * s]]
    )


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
        ]
    )


def frame_transform(c: float, s: float) -> np.ndarray:
    return np.array(
        [[c, s, 0, 0, 0, 0], [-s, c, 0, 0, 0, 0], [0, 0, 1, 0, 0, 0], [0, 0, 0, c, s, 0], [0, 0, 0, -s, c, 0], [0, 0, 0, 0, 0, 1]]
    )


def _element_dofs(idx: Dict[int, int], n1: int, n2: int, dof_per_node: int) -> List[int]:
    i = idx[n1] * dof_per_node
    j = idx[n2] * dof_per_node
    return list(range(i, i + dof_per_node)) + list(range(j, j + dof_per_node))


def _round_float(value: Any, digits: int = 9) -> float:
    return round(float(value), digits)


def _node_signature(model: Dict[str, Any]) -> List[Tuple[int, float, float]]:
    return sorted((int(n["id"]), _round_float(n["x"]), _round_float(n["y"])) for n in model.get("nodes", []))


def _member_signature(model: Dict[str, Any]) -> List[Tuple[int, int, str]]:
    signature = []
    for item in members(model):
        n1 = int(item["node1"])
        n2 = int(item["node2"])
        group = str(item.get("section_group", ""))
        signature.append((min(n1, n2), max(n1, n2), group))
    return sorted(signature)


def _support_signature(model: Dict[str, Any]) -> List[Tuple[int, Tuple[str, ...]]]:
    return sorted((node, tuple(constraints)) for node, constraints in support_constraints(model).items())


def _load_signature(model: Dict[str, Any]) -> List[Tuple[int, float, float, float]]:
    return sorted(
        (
            int(load["node_id"]),
            _round_float(load.get("fx", 0.0)),
            _round_float(load.get("fy", 0.0)),
            _round_float(load.get("mz", load.get("moment", 0.0))),
        )
        for load in model.get("loads", [])
    )


def _section_signature(model: Dict[str, Any]) -> Any:
    sections = model.get("sections", {})
    if "groups" in sections:
        sections = sections["groups"]
    if "A" in sections:
        return {"A": _round_float(sections["A"]), "I": _round_float(sections.get("I", 0.0))}
    return {
        key: {"A": _round_float(value["A"]), "I": _round_float(value.get("I", 0.0))}
        for key, value in sorted(sections.items())
        if isinstance(value, dict) and "A" in value
    }


def _compare_vector_maps(left: Dict[str, Any], right: Dict[str, Any], labels: List[str], prefix: str) -> Dict[str, Any]:
    common = sorted(set(map(str, left.keys())) & set(map(str, right.keys())), key=lambda x: int(x))
    rows = []
    abs_errors = []
    rel_errors = []
    for key in common:
        lvec = np.array([float(left[key].get(label, 0.0)) for label in labels])
        rvec = np.array([float(right[key].get(label, 0.0)) for label in labels])
        abs_error = float(np.linalg.norm(lvec - rvec))
        rel_error = abs_error / max(float(np.linalg.norm(rvec)), 1e-20)
        abs_errors.append(abs_error)
        rel_errors.append(rel_error)
        rows.append({"category": prefix, "id": key, "field": ",".join(labels), "abs_error": abs_error, "rel_error": rel_error})
    return {
        "metrics": {
            f"{prefix}_common_count": len(common),
            f"{prefix}_abs_max": max(abs_errors, default=None),
            f"{prefix}_rel_max": max(rel_errors, default=None),
            f"{prefix}_rel_mean": float(np.mean(rel_errors)) if rel_errors else None,
        },
        "rows": rows,
    }


def _compare_scalar_maps(left: Dict[str, Any], right: Dict[str, Any], field: str, prefix: str) -> Dict[str, Any]:
    common = sorted(set(map(str, left.keys())) & set(map(str, right.keys())), key=lambda x: int(x))
    rows = []
    abs_errors = []
    rel_errors = []
    for key in common:
        lval = float(left[key].get(field, 0.0))
        rval = float(right[key].get(field, 0.0))
        abs_error = abs(lval - rval)
        rel_error = abs_error / max(abs(rval), 1e-20)
        abs_errors.append(abs_error)
        rel_errors.append(rel_error)
        rows.append({"category": prefix, "id": key, "field": field, "abs_error": abs_error, "rel_error": rel_error})
    return {
        "metrics": {
            f"{prefix}_common_count": len(common),
            f"{prefix}_abs_max": max(abs_errors, default=None),
            f"{prefix}_rel_max": max(rel_errors, default=None),
            f"{prefix}_rel_mean": float(np.mean(rel_errors)) if rel_errors else None,
        },
        "rows": rows,
    }


def _frame_main_axial_metrics(framework: Dict[str, Any], abaqus: Dict[str, Any], threshold: float = 1.0e5) -> Dict[str, Any]:
    left = framework.get("element_results", {})
    right = abaqus.get("element_results", {})
    common = sorted(set(map(str, left.keys())) & set(map(str, right.keys())), key=lambda x: int(x))
    rel_errors = []
    abs_errors = []
    for key in common:
        fw = abs(float(left[key].get("axial_force", 0.0)))
        abq = abs(float(right[key].get("axial_force", 0.0)))
        scale = max(fw, abq)
        if scale < threshold:
            continue
        abs_errors.append(abs(fw - abq))
        rel_errors.append(abs(fw - abq) / max(scale, 1e-20))
    return {
        "frame_main_axial_threshold": threshold,
        "frame_main_axial_common_count": len(rel_errors),
        "frame_main_axial_abs_max": max(abs_errors, default=None),
        "frame_main_axial_rel_max": max(rel_errors, default=None),
        "frame_main_axial_rel_mean": float(np.mean(rel_errors)) if rel_errors else None,
    }


def _frame_component_displacement_metrics(framework: Dict[str, Any], abaqus: Dict[str, Any]) -> Dict[str, Any]:
    left = framework.get("node_displacements", {})
    right = abaqus.get("node_displacements", {})
    common = sorted(set(map(str, left.keys())) & set(map(str, right.keys())), key=lambda x: int(x))
    out: Dict[str, Any] = {}
    for label in ["ux", "uy"]:
        rel_errors = []
        abs_errors = []
        for key in common:
            fw = float(left[key].get(label, 0.0))
            abq = float(right[key].get(label, 0.0))
            abs_error = abs(fw - abq)
            if abs(abq) > 1e-10:
                rel_errors.append(abs_error / abs(abq))
            abs_errors.append(abs_error)
        out[f"frame_{label}_abs_max"] = max(abs_errors, default=None)
        out[f"frame_{label}_rel_max"] = max(rel_errors, default=None)
        out[f"frame_{label}_rel_mean"] = float(np.mean(rel_errors)) if rel_errors else None
    return out
