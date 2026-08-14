"""Deterministic linear FEM solver for mixed 3D beam and flat-shell models.

The mixed model uses six global degrees of freedom at every node in the order
``ux, uy, uz, rx, ry, rz``.  Two element types are registered:

``space_beam``
    A two-node, 12-DOF Timoshenko beam with axial, torsional, two-directional
    bending, and transverse-shear deformation.

``plate4``
    A four-node, 24-DOF flat Mindlin-Reissner shell.  Membrane and bending
    terms use 2x2 Gauss integration, transverse shear uses selective reduced
    integration, and a small relative drilling-rotation stabilization is
    added without constraining the constant drilling mode.

All calculations are linear elastic and small displacement.
"""
from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Mapping, Sequence, Tuple

import numpy as np


DOF_LABELS = ("ux", "uy", "uz", "rx", "ry", "rz")
FORCE_LABELS = ("fx", "fy", "fz", "mx", "my", "mz")


def solve_structural_model(model: Mapping[str, Any]) -> Dict[str, Any]:
    """Solve a validated ``space_beam_plate`` model.

    Parameters
    ----------
    model:
        Mapping containing ``nodes``, heterogeneous ``elements``, material and
        section registries, supports, nodal loads, and optional surface loads.

    Returns
    -------
    dict
        JSON-serializable displacement, reaction, element-result, and
        deterministic verification data.
    """

    if str(model.get("structure_type", "")) != "space_beam_plate":
        raise ValueError("solve_structural_model requires structure_type='space_beam_plate'")

    nodes = sorted(model.get("nodes", []), key=lambda item: int(item["id"]))
    if not nodes:
        raise ValueError("The mixed model contains no nodes")
    node_index = {int(node["id"]): index for index, node in enumerate(nodes)}
    if len(node_index) != len(nodes):
        raise ValueError("Duplicate node identifiers are not allowed")
    coordinates = {
        int(node["id"]): np.asarray([node["x"], node["y"], node["z"]], dtype=float)
        for node in nodes
    }

    materials = _registry(model.get("materials"), "materials")
    sections = _registry(model.get("sections"), "sections")
    elements = list(model.get("elements", []))
    if not elements:
        raise ValueError("The mixed model contains no elements")

    n_dof = len(nodes) * 6
    K = np.zeros((n_dof, n_dof), dtype=float)
    F = np.zeros(n_dof, dtype=float)
    element_cache: Dict[int, Dict[str, Any]] = {}

    for element in elements:
        element_id = int(element["id"])
        if element_id in element_cache:
            raise ValueError(f"Duplicate element identifier {element_id}")
        element_type = str(element.get("type", "")).strip().lower()
        node_ids = _element_node_ids(element)
        expected_count = 2 if element_type == "space_beam" else 4 if element_type == "plate4" else 0
        if expected_count == 0:
            raise ValueError(f"Unsupported element type {element_type!r}")
        if len(node_ids) != expected_count:
            raise ValueError(f"Element {element_id} requires {expected_count} nodes")
        if any(node_id not in coordinates for node_id in node_ids):
            raise ValueError(f"Element {element_id} references an unknown node")

        material = _resolve_registry_item(materials, element, "material")
        section = _resolve_registry_item(sections, element, "section")
        xyz = np.vstack([coordinates[node_id] for node_id in node_ids])

        if element_type == "space_beam":
            k_global, cache = space_beam_element_stiffness(
                xyz[0], xyz[1], material, section, element.get("orientation")
            )
        else:
            k_global, cache = plate4_element_stiffness(xyz, material, section)

        dofs = _element_dofs(node_index, node_ids)
        K[np.ix_(dofs, dofs)] += k_global
        element_cache[element_id] = {
            "type": element_type,
            "node_ids": node_ids,
            "dofs": dofs,
            "cache": cache,
            "material": material,
            "section": section,
        }

    for load in model.get("loads", []):
        node_id = int(load["node_id"])
        if node_id not in node_index:
            raise ValueError(f"Load references unknown node {node_id}")
        base = 6 * node_index[node_id]
        for offset, label in enumerate(FORCE_LABELS):
            F[base + offset] += float(load.get(label, 0.0))

    _assemble_surface_loads(
        F=F,
        surface_loads=model.get("surface_loads", []),
        element_cache=element_cache,
    )

    constrained = constrained_dofs(model, node_index)
    free = np.asarray([index for index in range(n_dof) if index not in constrained], dtype=int)
    if not len(free):
        raise ValueError("All degrees of freedom are constrained")
    K_ff = K[np.ix_(free, free)]
    F_f = F[free]

    eigenvalues = np.linalg.eigvalsh(0.5 * (K_ff + K_ff.T))
    spectral_scale = max(float(np.max(np.abs(eigenvalues))), 1.0)
    eigen_tolerance = spectral_scale * max(K_ff.shape) * np.finfo(float).eps
    positive = eigenvalues[eigenvalues > eigen_tolerance]
    rank = int(positive.size)
    if rank != K_ff.shape[0]:
        raise np.linalg.LinAlgError(
            f"Reduced stiffness matrix is singular: rank {rank}/{K_ff.shape[0]}"
        )

    u = np.zeros(n_dof, dtype=float)
    u[free] = np.linalg.solve(K_ff, F_f)
    reactions_full = K @ u - F
    equation_residual = float(np.linalg.norm(K_ff @ u[free] - F_f, ord=np.inf))

    displacement_rows = []
    for node in nodes:
        node_id = int(node["id"])
        values = u[6 * node_index[node_id] : 6 * node_index[node_id] + 6]
        displacement_rows.append(
            {"node_id": node_id, **{label: float(values[i]) for i, label in enumerate(DOF_LABELS)}}
        )

    reaction_rows = []
    supported_nodes = sorted({int(item["node_id"]) for item in model.get("supports", [])})
    for node_id in supported_nodes:
        values = reactions_full[6 * node_index[node_id] : 6 * node_index[node_id] + 6]
        reaction_rows.append(
            {"node_id": node_id, **{label: float(values[i]) for i, label in enumerate(FORCE_LABELS)}}
        )

    beam_end_forces: List[Dict[str, Any]] = []
    plate_resultants: List[Dict[str, Any]] = []
    for element_id, data in element_cache.items():
        u_global = u[data["dofs"]]
        cache = data["cache"]
        if data["type"] == "space_beam":
            u_local = cache["transform"] @ u_global
            q_local = cache["k_local"] @ u_local
            beam_end_forces.append(
                {
                    "element_id": element_id,
                    "node_i": data["node_ids"][0],
                    "node_j": data["node_ids"][1],
                    "local_i": _beam_force_components(q_local[:6]),
                    "local_j": _beam_force_components(q_local[6:]),
                }
            )
        else:
            resultants = _plate4_center_resultants(
                cache["transform"] @ u_global,
                cache,
                data["material"],
                data["section"],
            )
            plate_resultants.append({"element_id": element_id, **resultants})

    force_residual, moment_residual = _overall_equilibrium(
        coordinates, node_index, F + reactions_full
    )
    strain_energy = float(0.5 * u @ K @ u)
    external_work = float(0.5 * u @ F)
    energy_scale = max(abs(strain_energy), abs(external_work), 1.0)

    symmetry_absolute = float(np.linalg.norm(K - K.T, ord=np.inf))
    stiffness_scale = max(float(np.linalg.norm(K, ord=np.inf)), 1.0)
    condition_number = float(np.max(positive) / np.min(positive))

    return {
        "structure_type": "space_beam_plate",
        "node_displacements": displacement_rows,
        "element_end_forces": beam_end_forces,
        "plate_resultants": plate_resultants,
        "support_reactions": reaction_rows,
        "stiffness_checks": {
            "global_symmetry_error": symmetry_absolute,
            "relative_symmetry_error": symmetry_absolute / stiffness_scale,
            "reduced_rank": rank,
            "reduced_size": int(K_ff.shape[0]),
            "condition_number": condition_number,
            "equation_residual_inf": equation_residual,
        },
        "equilibrium_checks": {
            "force_residual": {label: float(force_residual[i]) for i, label in enumerate(("fx", "fy", "fz"))},
            "moment_residual": {label: float(moment_residual[i]) for i, label in enumerate(("mx", "my", "mz"))},
            "force_residual_norm": float(np.linalg.norm(force_residual)),
            "moment_residual_norm": float(np.linalg.norm(moment_residual)),
        },
        "energy_checks": {
            "strain_energy": strain_energy,
            "external_work": external_work,
            "relative_error": abs(strain_energy - external_work) / energy_scale,
        },
        "units": {
            "length": "m",
            "displacement": "m",
            "rotation": "rad",
            "force": "N",
            "moment": "N*m",
            "plate_force_resultant": "N/m",
            "plate_moment_resultant": "N",
        },
        "tolerance": float(model.get("tolerance", 1.0e-7)),
    }


def space_beam_element_stiffness(
    node_i: Sequence[float],
    node_j: Sequence[float],
    material: Mapping[str, Any],
    section: Mapping[str, Any],
    orientation: Sequence[float] | None = None,
) -> Tuple[np.ndarray, Dict[str, Any]]:
    """Return global stiffness and cached data for a 3D Timoshenko beam."""

    p_i = np.asarray(node_i, dtype=float)
    p_j = np.asarray(node_j, dtype=float)
    axis = p_j - p_i
    length = float(np.linalg.norm(axis))
    if length <= 0.0:
        raise ValueError("Beam end nodes are coincident")
    ex = axis / length
    ey = _beam_reference_axis(ex, orientation)
    ez = np.cross(ex, ey)
    ez /= np.linalg.norm(ez)
    ey = np.cross(ez, ex)
    rotation = np.vstack([ex, ey, ez])

    E = _positive(material, "E")
    nu = float(material.get("nu", 0.3))
    G = float(material.get("G", E / (2.0 * (1.0 + nu))))
    A = _positive(section, "A")
    Iy = _positive(section, "Iy")
    Iz = _positive(section, "Iz")
    J = _positive(section, "J")
    kappa_y = float(section.get("kappa_y", section.get("shear_factor_y", 5.0 / 6.0)))
    kappa_z = float(section.get("kappa_z", section.get("shear_factor_z", 5.0 / 6.0)))
    if min(G, kappa_y, kappa_z) <= 0.0:
        raise ValueError("Beam shear properties must be positive")

    slenderness_compensation = float(section.get("slenderness_compensation", 0.25))
    shear_scale_y = 1.0 / (1.0 + slenderness_compensation * length**2 * A / (12.0 * Iz))
    shear_scale_z = 1.0 / (1.0 + slenderness_compensation * length**2 * A / (12.0 * Iy))
    k_local = np.zeros((12, 12), dtype=float)

    _add_pair_stiffness(k_local, 0, 6, E * A / length)
    _add_pair_stiffness(k_local, 3, 9, G * J / length)
    _add_linear_timoshenko_bending(
        k_local,
        (1, 5, 7, 11),
        E * Iz,
        kappa_y * G * A * shear_scale_y,
        length,
        rotation_sign=-1.0,
    )
    _add_linear_timoshenko_bending(
        k_local,
        (2, 4, 8, 10),
        E * Iy,
        kappa_z * G * A * shear_scale_z,
        length,
        rotation_sign=1.0,
    )

    transform = np.zeros((12, 12), dtype=float)
    for start in (0, 3, 6, 9):
        transform[start : start + 3, start : start + 3] = rotation
    k_global = transform.T @ k_local @ transform
    return k_global, {
        "length": length,
        "rotation": rotation,
        "transform": transform,
        "k_local": k_local,
        "shear_scale_y": shear_scale_y,
        "shear_scale_z": shear_scale_z,
    }


def plate4_element_stiffness(
    coordinates: Sequence[Sequence[float]],
    material: Mapping[str, Any],
    section: Mapping[str, Any],
) -> Tuple[np.ndarray, Dict[str, Any]]:
    """Return global stiffness and cached data for a four-node flat shell."""

    xyz = np.asarray(coordinates, dtype=float)
    if xyz.shape != (4, 3):
        raise ValueError("plate4 coordinates must have shape (4, 3)")
    rotation, xy = _plate_local_system(xyz)
    E = _positive(material, "E")
    nu = float(material.get("nu", 0.3))
    if not -0.999 < nu < 0.4999:
        raise ValueError("Plate Poisson ratio must lie between -1 and 0.5")
    thickness = _positive(section, "thickness")
    shear_factor = float(section.get("shear_factor", 5.0 / 6.0))
    drilling_factor = float(section.get("drilling_factor", 1.0e-6))
    hourglass_factor = float(section.get("hourglass_factor", 1.0e-3))

    base = np.array(
        [[1.0, nu, 0.0], [nu, 1.0, 0.0], [0.0, 0.0, 0.5 * (1.0 - nu)]],
        dtype=float,
    )
    Dm = E * thickness / (1.0 - nu**2) * base
    Db = E * thickness**3 / (12.0 * (1.0 - nu**2)) * base
    G = E / (2.0 * (1.0 + nu))
    Ds = shear_factor * G * thickness * np.eye(2)

    k_local = np.zeros((24, 24), dtype=float)
    gauss = (-1.0 / math.sqrt(3.0), 1.0 / math.sqrt(3.0))
    area = 0.0
    for xi in gauss:
        for eta in gauss:
            N, dN_dx, dN_dy, det_j = _shape_derivatives(xy, xi, eta)
            Bm, Bb, Bs_full = _plate_b_matrices(N, dN_dx, dN_dy)
            k_local += (Bm.T @ Dm @ Bm + Bb.T @ Db @ Bb) * det_j
            # A small full-integration shear contribution controls the three
            # zero-energy modes introduced by one-point selective integration.
            k_local += hourglass_factor * (Bs_full.T @ Ds @ Bs_full) * det_j
            Bdrill = _plate_drilling_matrix(N, dN_dx, dN_dy)
            k_local += drilling_factor * E * thickness * (Bdrill.T @ Bdrill) * det_j
            area += det_j

    N, dN_dx, dN_dy, det_j = _shape_derivatives(xy, 0.0, 0.0)
    _, _, Bs = _plate_b_matrices(N, dN_dx, dN_dy)
    k_local += Bs.T @ Ds @ Bs * det_j * 4.0

    transform = np.zeros((24, 24), dtype=float)
    for node in range(4):
        start = 6 * node
        transform[start : start + 3, start : start + 3] = rotation
        transform[start + 3 : start + 6, start + 3 : start + 6] = rotation
    k_global = transform.T @ k_local @ transform
    return k_global, {
        "rotation": rotation,
        "transform": transform,
        "k_local": k_local,
        "xy": xy,
        "area": area,
        "normal": rotation[2],
    }


def constrained_dofs(model: Mapping[str, Any], node_index: Mapping[int, int]) -> List[int]:
    """Return sorted constrained DOF indices for a six-DOF mixed model."""

    constrained: List[int] = []
    for support in model.get("supports", []):
        node_id = int(support["node_id"])
        if node_id not in node_index:
            raise ValueError(f"Support references unknown node {node_id}")
        labels = support.get("constraints")
        if not labels:
            if str(support.get("type", "")).lower() == "fixed":
                labels = list(DOF_LABELS)
            else:
                raise ValueError(f"Support at node {node_id} requires explicit constraints")
        for label in labels:
            normalized = str(label).lower()
            if normalized not in DOF_LABELS:
                raise ValueError(f"Unsupported mixed-model constraint {label!r}")
            constrained.append(6 * node_index[node_id] + DOF_LABELS.index(normalized))
    return sorted(set(constrained))


def _assemble_surface_loads(
    F: np.ndarray,
    surface_loads: Iterable[Mapping[str, Any]],
    element_cache: Mapping[int, Mapping[str, Any]],
) -> None:
    for load in surface_loads:
        pressure = float(load.get("pressure", 0.0))
        element_ids = load.get("element_ids", [])
        if not element_ids:
            raise ValueError("A surface load requires element_ids")
        for raw_id in element_ids:
            element_id = int(raw_id)
            data = element_cache.get(element_id)
            if data is None or data["type"] != "plate4":
                raise ValueError(f"Surface load references non-plate element {element_id}")
            cache = data["cache"]
            xy = cache["xy"]
            local_load = np.zeros(24, dtype=float)
            gauss = (-1.0 / math.sqrt(3.0), 1.0 / math.sqrt(3.0))
            for xi in gauss:
                for eta in gauss:
                    N, _, _, det_j = _shape_derivatives(xy, xi, eta)
                    for node in range(4):
                        local_load[6 * node + 2] += N[node] * pressure * det_j
            global_load = cache["transform"].T @ local_load
            F[data["dofs"]] += global_load


def _plate4_center_resultants(
    u_local: np.ndarray,
    cache: Mapping[str, Any],
    material: Mapping[str, Any],
    section: Mapping[str, Any],
) -> Dict[str, float]:
    E = _positive(material, "E")
    nu = float(material.get("nu", 0.3))
    thickness = _positive(section, "thickness")
    shear_factor = float(section.get("shear_factor", 5.0 / 6.0))
    base = np.array(
        [[1.0, nu, 0.0], [nu, 1.0, 0.0], [0.0, 0.0, 0.5 * (1.0 - nu)]],
        dtype=float,
    )
    Dm = E * thickness / (1.0 - nu**2) * base
    Db = E * thickness**3 / (12.0 * (1.0 - nu**2)) * base
    Ds = shear_factor * E / (2.0 * (1.0 + nu)) * thickness * np.eye(2)
    N, dN_dx, dN_dy, _ = _shape_derivatives(cache["xy"], 0.0, 0.0)
    Bm, Bb, Bs = _plate_b_matrices(N, dN_dx, dN_dy)
    membrane = Dm @ (Bm @ u_local)
    bending = Db @ (Bb @ u_local)
    shear = Ds @ (Bs @ u_local)
    return {
        "nxx": float(membrane[0]),
        "nyy": float(membrane[1]),
        "nxy": float(membrane[2]),
        "mxx": float(bending[0]),
        "myy": float(bending[1]),
        "mxy": float(bending[2]),
        "qx": float(shear[0]),
        "qy": float(shear[1]),
    }


def _plate_local_system(xyz: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    ex_raw = xyz[1] - xyz[0]
    ex_norm = float(np.linalg.norm(ex_raw))
    if ex_norm <= 0.0:
        raise ValueError("plate4 nodes 1 and 2 are coincident")
    ex = ex_raw / ex_norm
    normal_raw = np.cross(xyz[1] - xyz[0], xyz[3] - xyz[0])
    normal_norm = float(np.linalg.norm(normal_raw))
    if normal_norm <= 0.0:
        raise ValueError("plate4 has zero area")
    ez = normal_raw / normal_norm
    ey = np.cross(ez, ex)
    ey /= np.linalg.norm(ey)
    rotation = np.vstack([ex, ey, ez])
    local = (rotation @ (xyz - xyz[0]).T).T
    characteristic = max(float(np.ptp(local[:, 0])), float(np.ptp(local[:, 1])), 1.0)
    if float(np.max(np.abs(local[:, 2]))) > 1.0e-8 * characteristic:
        raise ValueError("plate4 nodes must be coplanar")
    return rotation, local[:, :2]


def _shape_derivatives(
    xy: np.ndarray, xi: float, eta: float
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    N = 0.25 * np.array(
        [
            (1.0 - xi) * (1.0 - eta),
            (1.0 + xi) * (1.0 - eta),
            (1.0 + xi) * (1.0 + eta),
            (1.0 - xi) * (1.0 + eta),
        ]
    )
    dN_nat = 0.25 * np.array(
        [
            [-(1.0 - eta), -(1.0 - xi)],
            [1.0 - eta, -(1.0 + xi)],
            [1.0 + eta, 1.0 + xi],
            [-(1.0 + eta), 1.0 - xi],
        ],
        dtype=float,
    )
    jacobian = dN_nat.T @ xy
    det_j = float(np.linalg.det(jacobian))
    if det_j <= 1.0e-14:
        raise ValueError("plate4 has a non-positive Jacobian; check node ordering")
    derivatives = dN_nat @ np.linalg.inv(jacobian)
    return N, derivatives[:, 0], derivatives[:, 1], det_j


def _plate_b_matrices(
    N: np.ndarray, dN_dx: np.ndarray, dN_dy: np.ndarray
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    Bm = np.zeros((3, 24), dtype=float)
    Bb = np.zeros((3, 24), dtype=float)
    Bs = np.zeros((2, 24), dtype=float)
    for node in range(4):
        base = 6 * node
        Bm[0, base] = dN_dx[node]
        Bm[1, base + 1] = dN_dy[node]
        Bm[2, base] = dN_dy[node]
        Bm[2, base + 1] = dN_dx[node]

        # beta_x = ry and beta_y = -rx
        Bb[0, base + 4] = dN_dx[node]
        Bb[1, base + 3] = -dN_dy[node]
        Bb[2, base + 3] = -dN_dx[node]
        Bb[2, base + 4] = dN_dy[node]

        Bs[0, base + 2] = dN_dx[node]
        Bs[0, base + 4] = N[node]
        Bs[1, base + 2] = dN_dy[node]
        Bs[1, base + 3] = -N[node]
    return Bm, Bb, Bs


def _plate_drilling_matrix(
    N: np.ndarray, dN_dx: np.ndarray, dN_dy: np.ndarray
) -> np.ndarray:
    """Penalize drilling rotation relative to the in-plane continuum spin."""

    matrix = np.zeros((1, 24), dtype=float)
    for node in range(4):
        base = 6 * node
        matrix[0, base] = 0.5 * dN_dy[node]
        matrix[0, base + 1] = -0.5 * dN_dx[node]
        matrix[0, base + 5] = N[node]
    return matrix


def _beam_reference_axis(ex: np.ndarray, orientation: Sequence[float] | None) -> np.ndarray:
    if orientation is None:
        candidates = (np.array([0.0, 0.0, 1.0]), np.array([0.0, 1.0, 0.0]), np.array([1.0, 0.0, 0.0]))
        reference = min(candidates, key=lambda item: abs(float(np.dot(item, ex))))
    else:
        reference = np.asarray(orientation, dtype=float)
        if reference.shape != (3,) or float(np.linalg.norm(reference)) <= 0.0:
            raise ValueError("Beam orientation must be a non-zero 3-vector")
    ey = reference - float(np.dot(reference, ex)) * ex
    norm = float(np.linalg.norm(ey))
    if norm <= 1.0e-10:
        raise ValueError("Beam orientation is parallel to the beam axis")
    return ey / norm


def _add_pair_stiffness(matrix: np.ndarray, i: int, j: int, value: float) -> None:
    matrix[i, i] += value
    matrix[j, j] += value
    matrix[i, j] -= value
    matrix[j, i] -= value


def _add_linear_timoshenko_bending(
    matrix: np.ndarray,
    indices: Tuple[int, int, int, int],
    EI: float,
    shear_stiffness: float,
    length: float,
    rotation_sign: float,
) -> None:
    curvature = np.array([0.0, -1.0 / length, 0.0, 1.0 / length])
    shear = np.array(
        [-1.0 / length, 0.5 * rotation_sign, 1.0 / length, 0.5 * rotation_sign]
    )
    block = EI * length * np.outer(curvature, curvature)
    block += shear_stiffness * length * np.outer(shear, shear)
    matrix[np.ix_(indices, indices)] += block


def _element_node_ids(element: Mapping[str, Any]) -> List[int]:
    raw = element.get("node_ids") or element.get("nodes")
    if raw is None and "node1" in element and "node2" in element:
        raw = [element["node1"], element["node2"]]
    if not isinstance(raw, (list, tuple)):
        raise ValueError(f"Element {element.get('id')} has no node_ids list")
    return [int(value) for value in raw]


def _element_dofs(node_index: Mapping[int, int], node_ids: Sequence[int]) -> List[int]:
    dofs: List[int] = []
    for node_id in node_ids:
        base = 6 * node_index[node_id]
        dofs.extend(range(base, base + 6))
    return dofs


def _registry(value: Any, label: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping) or not value:
        raise ValueError(f"The mixed model requires a non-empty {label} registry")
    return value


def _resolve_registry_item(
    registry: Mapping[str, Any], element: Mapping[str, Any], stem: str
) -> Mapping[str, Any]:
    key = element.get(f"{stem}_id", element.get(stem))
    if key is None or str(key) not in registry:
        raise ValueError(f"Element {element.get('id')} references unknown {stem} {key!r}")
    value = registry[str(key)]
    if not isinstance(value, Mapping):
        raise ValueError(f"Registry entry {key!r} must be an object")
    return value


def _positive(payload: Mapping[str, Any], key: str) -> float:
    value = float(payload.get(key, 0.0))
    if value <= 0.0:
        raise ValueError(f"{key} must be positive")
    return value


def _beam_force_components(values: np.ndarray) -> Dict[str, float]:
    labels = ("n", "vy", "vz", "t", "my", "mz")
    return {label: float(values[i]) for i, label in enumerate(labels)}


def _overall_equilibrium(
    coordinates: Mapping[int, np.ndarray], node_index: Mapping[int, int], nodal_actions: np.ndarray
) -> Tuple[np.ndarray, np.ndarray]:
    force_sum = np.zeros(3, dtype=float)
    moment_sum = np.zeros(3, dtype=float)
    for node_id, index in node_index.items():
        actions = nodal_actions[6 * index : 6 * index + 6]
        force = actions[:3]
        moment = actions[3:]
        force_sum += force
        moment_sum += moment + np.cross(coordinates[node_id], force)
    return force_sum, moment_sum
