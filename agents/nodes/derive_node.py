"""
理论推导节点：生成详细的力学推导过程
"""
import json
from typing import Dict, Any
from langchain_core.messages import HumanMessage, SystemMessage
from prompts.system_prompts import SYSTEM_PROMPT, DERIVE_PROMPT
from tools.json_utils import extract_json_object
from tools.terminal_display import display_derivation


def derive_equations_node(state: Dict[str, Any], llm) -> Dict[str, Any]:
    """
    进行详细的理论推导
    
    Args:
        state: 当前状态
        llm: 语言模型
        
    Returns:
        更新后的状态
    """
    solution_plan = state.get("solution_plan", "")
    parsed_problem = state.get("parsed_problem", {})
    structure_type = parsed_problem.get("structure_type", "plane_truss")
    
    # 构建提示
    prompt = DERIVE_PROMPT.format(
        solution_plan=json.dumps(solution_plan, indent=2, ensure_ascii=False),
        parsed_problem=json.dumps(parsed_problem, indent=2, ensure_ascii=False)
    )
    
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=prompt)
    ]
    
    content = ""
    try:
        response = llm.invoke(messages)
        content = response.content
        derivation_data = extract_json_object(content)
        derivation_validation = {"passed": True, "errors": [], "warnings": []}
    except Exception as exc:
        derivation_data = _default_derivation(structure_type, str(exc), content)
        derivation_data["warnings"] = []
        derivation_validation = {
            "passed": False,
            "error_type": _classify_derivation_error(exc),
            "errors": [str(exc)],
            "warnings": [_fallback_warning(exc)],
        }

    derivation_data = _ensure_derivation_defaults(derivation_data, structure_type)
    
    display_derivation(derivation_data, derivation_validation)
    
    return {
        **state,
        "derivation": derivation_data,
        "derivation_validation": derivation_validation,
        "current_step": "derive_equations"
    }


def _default_derivation(
    structure_type: str = "plane_truss",
    parse_error: str = "",
    raw_text: str = "",
) -> Dict[str, Any]:
    if structure_type == "plane_frame":
        return _default_frame_derivation(parse_error, raw_text)
    if structure_type == "space_beam_plate":
        return _default_mixed_derivation(parse_error, raw_text)

    return {
        "structure_type": structure_type,
        "method": "direct_stiffness_method",
        "dof_per_node": 2,
        "element_stiffness": {
            "local_latex": r"k^e=\frac{EA}{L}\begin{bmatrix}1&0&-1&0\\0&0&0&0\\-1&0&1&0\\0&0&0&0\end{bmatrix}",
            "global_latex": r"K^e=\frac{EA}{L}\begin{bmatrix}c^2&cs&-c^2&-cs\\cs&s^2&-cs&-s^2\\-c^2&-cs&c^2&cs\\-cs&-s^2&cs&s^2\end{bmatrix}",
            "code_formula": "k = (E*A/L) * [[c*c, c*s, -c*c, -c*s], [c*s, s*s, -c*s, -s*s], [-c*c, -c*s, c*c, c*s], [-c*s, -s*s, c*s, s*s]]",
        },
        "coordinate_transform": {
            "latex": r"T=\begin{bmatrix}c&s&0&0\\-s&c&0&0\\0&0&c&s\\0&0&-s&c\end{bmatrix}",
            "direction_cosines": "c=(xj-xi)/L, s=(yj-yi)/L",
        },
        "global_stiffness": {
            "dimension": "2j x 2j",
            "assembly_rule": "for a,b in element_dofs: K[element_dofs[a], element_dofs[b]] += k_e[a,b]",
            "dof_map_rule": "node i -> [2*(i-1), 2*(i-1)+1]",
            "latex": r"K=\sum_e A_e^T K^e A_e",
        },
        "boundary_conditions": {
            "method": "delete_constrained_rows_and_columns",
            "latex": r"K_{ff}u_f=F_f",
        },
        "displacements": {
            "solver": "np.linalg.solve(K_ff, F_f)",
            "latex": r"u_f=K_{ff}^{-1}F_f",
        },
        "member_force_recovery": {
            "sign_convention": "positive_tension",
            "latex": r"N=\frac{EA}{L}[-c,-s,c,s]u_e",
        },
        "support_reactions": {
            "latex": r"R=Ku-F",
        },
        "stiffness_checks": {
            "global_symmetry": r"\|K-K^T\|",
            "reduced_solvability": "rank(K_ff)==size(K_ff)",
        },
        "summary_latex": raw_text,
        "warnings": [f"推导JSON解析失败，使用默认公式: {parse_error}"] if parse_error else [],
    }


def _default_frame_derivation(parse_error: str = "", raw_text: str = "") -> Dict[str, Any]:
    return {
        "structure_type": "plane_frame",
        "method": "direct_stiffness_method",
        "dof_per_node": 3,
        "element_stiffness": {
            "local_latex": r"k^e_{frame}=\begin{bmatrix}EA/L&0&0&-EA/L&0&0\\0&12EI/L^3&6EI/L^2&0&-12EI/L^3&6EI/L^2\\0&6EI/L^2&4EI/L&0&-6EI/L^2&2EI/L\\-EA/L&0&0&EA/L&0&0\\0&-12EI/L^3&-6EI/L^2&0&12EI/L^3&-6EI/L^2\\0&6EI/L^2&2EI/L&0&-6EI/L^2&4EI/L\end{bmatrix}",
            "global_latex": r"K^e=T^T k^e_{frame}T",
            "code_formula": "Use 6x6 Euler-Bernoulli frame local stiffness with E, A, I, L and transform by T",
        },
        "coordinate_transform": {
            "latex": r"T=\begin{bmatrix}c&s&0&0&0&0\\-s&c&0&0&0&0\\0&0&1&0&0&0\\0&0&0&c&s&0\\0&0&0&-s&c&0\\0&0&0&0&0&1\end{bmatrix}",
            "direction_cosines": "c=(xj-xi)/L, s=(yj-yi)/L",
        },
        "global_stiffness": {
            "dimension": "3j x 3j",
            "assembly_rule": "for a,b in element_dofs: K[element_dofs[a], element_dofs[b]] += k_e[a,b]",
            "dof_map_rule": "node i -> [3*(i-1), 3*(i-1)+1, 3*(i-1)+2]",
            "latex": r"K=\sum_e A_e^T T^T k^e_{frame}T A_e",
        },
        "boundary_conditions": {
            "method": "delete_constrained_rows_and_columns",
            "latex": r"K_{ff}u_f=F_f",
        },
        "displacements": {
            "solver": "np.linalg.solve(K_ff, F_f)",
            "latex": r"u_f=K_{ff}^{-1}F_f",
        },
        "member_force_recovery": {
            "sign_convention": "local_frame_end_forces",
            "latex": r"q^e=k^e_{frame}T u^e",
        },
        "support_reactions": {
            "latex": r"R=Ku-F",
        },
        "stiffness_checks": {
            "global_symmetry": r"\|K-K^T\|",
            "reduced_solvability": "rank(K_ff)==size(K_ff)",
        },
        "summary_latex": raw_text,
        "warnings": [f"推导JSON解析失败，使用默认刚架公式: {parse_error}"] if parse_error else [],
    }


def _default_mixed_derivation(parse_error: str = "", raw_text: str = "") -> Dict[str, Any]:
    return {
        "structure_type": "space_beam_plate",
        "method": "direct_stiffness_method",
        "dof_per_node": 6,
        "element_stiffness": {
            "space_beam": {
                "size": "12x12",
                "theory": "3D Timoshenko beam with axial, torsion, biaxial bending, and transverse shear",
                "global_latex": r"K_b^e=T_b^T k_b^e T_b",
                "code_formula": "tools.mixed_fem.space_beam_element_stiffness",
            },
            "plate4": {
                "size": "24x24",
                "theory": "Mindlin-Reissner flat shell with membrane, bending, selective shear integration, hourglass and drilling stabilization",
                "global_latex": r"K_p^e=T_p^T\int_A(B_m^TD_mB_m+B_b^TD_bB_b+B_s^TD_sB_s)dA\,T_p",
                "code_formula": "tools.mixed_fem.plate4_element_stiffness",
            },
        },
        "coordinate_transform": {
            "latex": r"u_l=T u_g,\quad K_g=T^T K_l T",
            "direction_cosines": "beam local triad from axis and orientation; plate local triad from ordered corner nodes",
        },
        "global_stiffness": {
            "dimension": "6j x 6j",
            "assembly_rule": "dispatch by element.type and scatter-add through six-DOF node maps",
            "dof_map_rule": "node i -> 6*(i-1)+[0,1,2,3,4,5]",
            "latex": r"K=\sum_e A_e^T K_e A_e",
        },
        "boundary_conditions": {"method": "delete_constrained_rows_and_columns", "latex": r"K_{ff}u_f=F_f"},
        "displacements": {"solver": "np.linalg.solve(K_ff, F_f)", "latex": r"u_f=K_{ff}^{-1}F_f"},
        "member_force_recovery": {
            "sign_convention": "local_beam_end_forces_and_plate_section_resultants",
            "latex": r"q_b^e=k_b^e u_b^e,\quad \{N,M,Q\}=\{D_m\epsilon,D_b\kappa,D_s\gamma\}",
        },
        "support_reactions": {"latex": r"R=Ku-F"},
        "stiffness_checks": {
            "global_symmetry": r"\|K-K^T\|/\|K\|",
            "reduced_solvability": "rank(K_ff)==size(K_ff)",
            "equilibrium": "sum Fx,Fy,Fz,Mx,My,Mz",
            "energy": r"U=\frac12u^TKu=\frac12u^TF",
        },
        "summary_latex": raw_text,
        "warnings": [f"推导JSON解析失败，使用内置空间梁-平板壳公式: {parse_error}"] if parse_error else [],
    }


def _ensure_derivation_defaults(derivation: Dict[str, Any], structure_type: str) -> Dict[str, Any]:
    structure_type = structure_type if structure_type in {"plane_truss", "plane_frame", "space_beam_plate"} else "plane_truss"
    defaults = _default_derivation(structure_type)
    if not isinstance(derivation, dict):
        return defaults

    merged = {**defaults, **derivation}
    merged["structure_type"] = structure_type
    merged["method"] = "direct_stiffness_method"
    merged["dof_per_node"] = 6 if structure_type == "space_beam_plate" else 3 if structure_type == "plane_frame" else 2
    for key in [
        "element_stiffness",
        "coordinate_transform",
        "global_stiffness",
        "boundary_conditions",
        "displacements",
        "member_force_recovery",
        "support_reactions",
        "stiffness_checks",
    ]:
        if not isinstance(merged.get(key), dict):
            merged[key] = defaults[key]
    return merged


def _classify_derivation_error(exc: Exception) -> str:
    text = f"{type(exc).__name__}: {exc}".lower()
    if "connection" in text or "timeout" in text or "disconnected" in text:
        return "llm_connection_error"
    return "derivation_parse_error"


def _fallback_warning(exc: Exception) -> str:
    if _classify_derivation_error(exc) == "llm_connection_error":
        return "理论推导服务连接失败，已使用内置直接刚度法公式兜底"
    return "LLM推导JSON不可解析，已使用内置直接刚度法公式兜底"
