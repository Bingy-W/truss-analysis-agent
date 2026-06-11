"""
Framework-side stiffness reconstruction for plane truss and plane frame models.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

import numpy as np


def rebuild_stiffness(parsed_problem: Dict[str, Any]) -> Dict[str, Any]:
    """Rebuild the global stiffness matrix from parsed structural data."""
    structure_type = _structure_type(parsed_problem)
    dof_labels = ["ux", "uy"] if structure_type == "plane_truss" else ["ux", "uy", "theta"]
    dof_per_node = len(dof_labels)
    nodes = sorted(parsed_problem.get("nodes", []), key=lambda item: int(item["id"]))
    node_index = {int(node["id"]): index for index, node in enumerate(nodes)}
    n_dof = len(nodes) * dof_per_node
    K = np.zeros((n_dof, n_dof), dtype=float)

    E = float(parsed_problem["materials"]["E"])
    A = float(parsed_problem["sections"]["A"])
    I = float(parsed_problem["sections"].get("I", 0.0)) if structure_type == "plane_frame" else 0.0

    element_data = []
    for member in parsed_problem.get("members", []):
        member_id = int(member["id"])
        node1 = int(member["node1"])
        node2 = int(member["node2"])
        n1 = _node_by_id(nodes, node1)
        n2 = _node_by_id(nodes, node2)
        dx = float(n2["x"]) - float(n1["x"])
        dy = float(n2["y"]) - float(n1["y"])
        L = math.hypot(dx, dy)
        if L <= 0:
            raise ValueError(f"杆件 {member_id} 两端节点重合，无法重建刚度矩阵")
        c = dx / L
        s = dy / L

        if structure_type == "plane_frame":
            k_global = _frame_element_stiffness(E, A, I, L, c, s)
            dofs = _element_dofs(node_index, node1, node2, dof_per_node)
        else:
            k_global = _truss_element_stiffness(E, A, L, c, s)
            dofs = _element_dofs(node_index, node1, node2, dof_per_node)

        for a, row in enumerate(dofs):
            for b, col in enumerate(dofs):
                K[row, col] += k_global[a, b]

        element_data.append(
            {
                "member_id": member_id,
                "node1": node1,
                "node2": node2,
                "length": L,
                "c": c,
                "s": s,
                "dofs": dofs,
            }
        )

    constrained = constrained_dofs(parsed_problem, node_index=node_index, dof_per_node=dof_per_node)
    free = [dof for dof in range(n_dof) if dof not in constrained]
    K_ff = K[np.ix_(free, free)] if free else np.zeros((0, 0), dtype=float)

    rank = int(np.linalg.matrix_rank(K_ff)) if K_ff.size else 0
    size = int(K_ff.shape[0])
    condition_number = float(np.linalg.cond(K_ff)) if size and rank == size else float("inf")
    symmetry_error = float(np.linalg.norm(K - K.T, ord=np.inf)) if K.size else 0.0

    return {
        "structure_type": structure_type,
        "dof_per_node": dof_per_node,
        "dof_labels": dof_labels,
        "nodes": nodes,
        "node_index": node_index,
        "elements": element_data,
        "K": K,
        "K_ff": K_ff,
        "free_dofs": free,
        "constrained_dofs": constrained,
        "global_symmetry_error": symmetry_error,
        "reduced_rank": rank,
        "reduced_size": size,
        "condition_number": condition_number,
    }


def constrained_dofs(
    parsed_problem: Dict[str, Any],
    node_index: Optional[Dict[int, int]] = None,
    dof_per_node: Optional[int] = None,
) -> List[int]:
    """Return constrained global DOF indices from support definitions."""
    structure_type = _structure_type(parsed_problem)
    dof_per_node = dof_per_node or (2 if structure_type == "plane_truss" else 3)
    if node_index is None:
        nodes = sorted(parsed_problem.get("nodes", []), key=lambda item: int(item["id"]))
        node_index = {int(node["id"]): index for index, node in enumerate(nodes)}

    constrained: List[int] = []
    for support in parsed_problem.get("supports", []):
        node_id = int(support["node_id"])
        if node_id not in node_index:
            continue
        base = node_index[node_id] * dof_per_node
        explicit = support.get("constraints")
        if isinstance(explicit, list) and explicit:
            labels = ["ux", "uy"] if dof_per_node == 2 else ["ux", "uy", "theta"]
            for item in explicit:
                if item in labels:
                    constrained.append(base + labels.index(item))
            continue

        support_type = str(support.get("type", "")).lower()
        if support_type == "roller":
            constrained.append(base + 1)
        elif support_type == "pinned":
            constrained.extend([base, base + 1])
        elif support_type == "fixed":
            constrained.extend([base, base + 1])
            if dof_per_node == 3:
                constrained.append(base + 2)

    return sorted(set(constrained))


def load_vector(parsed_problem: Dict[str, Any], dof_per_node: int, node_index: Dict[int, int]) -> np.ndarray:
    F = np.zeros(len(node_index) * dof_per_node, dtype=float)
    for load in parsed_problem.get("loads", []):
        node_id = int(load["node_id"])
        if node_id not in node_index:
            continue
        base = node_index[node_id] * dof_per_node
        F[base] += float(load.get("fx", 0.0))
        F[base + 1] += float(load.get("fy", 0.0))
        if dof_per_node == 3:
            F[base + 2] += float(load.get("mz", load.get("moment", 0.0)))
    return F


def _structure_type(parsed_problem: Dict[str, Any]) -> str:
    return parsed_problem.get("structure_type") or parsed_problem.get("analysis_model", {}).get("structure_type", "plane_truss")


def _node_by_id(nodes: List[Dict[str, Any]], node_id: int) -> Dict[str, Any]:
    for node in nodes:
        if int(node["id"]) == node_id:
            return node
    raise ValueError(f"节点 {node_id} 不存在")


def _element_dofs(node_index: Dict[int, int], node1: int, node2: int, dof_per_node: int) -> List[int]:
    i = node_index[node1] * dof_per_node
    j = node_index[node2] * dof_per_node
    return list(range(i, i + dof_per_node)) + list(range(j, j + dof_per_node))


def _truss_element_stiffness(E: float, A: float, L: float, c: float, s: float) -> np.ndarray:
    return (E * A / L) * np.array(
        [
            [c * c, c * s, -c * c, -c * s],
            [c * s, s * s, -c * s, -s * s],
            [-c * c, -c * s, c * c, c * s],
            [-c * s, -s * s, c * s, s * s],
        ],
        dtype=float,
    )


def _frame_element_stiffness(E: float, A: float, I: float, L: float, c: float, s: float) -> np.ndarray:
    EA_L = E * A / L
    EI = E * I
    k_local = np.array(
        [
            [EA_L, 0, 0, -EA_L, 0, 0],
            [0, 12 * EI / L**3, 6 * EI / L**2, 0, -12 * EI / L**3, 6 * EI / L**2],
            [0, 6 * EI / L**2, 4 * EI / L, 0, -6 * EI / L**2, 2 * EI / L],
            [-EA_L, 0, 0, EA_L, 0, 0],
            [0, -12 * EI / L**3, -6 * EI / L**2, 0, 12 * EI / L**3, -6 * EI / L**2],
            [0, 6 * EI / L**2, 2 * EI / L, 0, -6 * EI / L**2, 4 * EI / L],
        ],
        dtype=float,
    )
    T = np.array(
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
    return T.T @ k_local @ T
