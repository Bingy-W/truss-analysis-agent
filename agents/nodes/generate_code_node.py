"""
代码生成节点：生成Python代码实现杆系结构分析
"""
import json
from typing import Dict, Any
from langchain_core.messages import HumanMessage, SystemMessage
from prompts.system_prompts import SYSTEM_PROMPT, GENERATE_CODE_PROMPT
from tools.code_validator import validate_generated_code
from tools.terminal_display import debug_output_enabled, display_code_generation


def generate_code_node(state: Dict[str, Any], llm) -> Dict[str, Any]:
    """
    生成杆系结构分析代码
    
    Args:
        state: 当前状态
        llm: 语言模型
        
    Returns:
        更新后的状态
    """
    derivation = state.get("derivation", {})
    parsed_problem = state.get("parsed_problem", {})

    if parsed_problem.get("structure_type") == "space_beam_plate":
        code = _mixed_model_driver_code(parsed_problem)
        code, code_validation = validate_generated_code(code)
        display_code_generation(code_validation)
        return {
            **state,
            "generated_code": code,
            "generated_code_validation": code_validation,
            "current_step": "generate_code",
        }
    
    # 构建提示
    prompt = GENERATE_CODE_PROMPT.format(
        derivation=json.dumps(derivation, indent=2, ensure_ascii=False),
        parsed_problem=json.dumps(parsed_problem, indent=2, ensure_ascii=False)
    )
    
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=prompt)
    ]
    
    # 调用LLM
    response = llm.invoke(messages)
    raw_code = response.content
    code, code_validation = validate_generated_code(raw_code)
    
    display_code_generation(code_validation)
    if debug_output_enabled():
        print("调试：生成代码预览")
        print(code[:500] + "..." if len(code) > 500 else code)
    
    return {
        **state,
        "generated_code": code,
        "generated_code_validation": code_validation,
        "current_step": "generate_code"
    }


def _mixed_model_driver_code(parsed_problem: Dict[str, Any]) -> str:
    """Create a compact deterministic driver for the registered mixed solver."""

    model_json = json.dumps(parsed_problem, ensure_ascii=False, separators=(",", ":"))
    return f'''import json
import numpy as np
import matplotlib.pyplot as plt
from tools.mixed_fem import solve_structural_model

model = json.loads({model_json!r})
analysis_result = solve_structural_model(model)
_ = analysis_result["element_end_forces"]
_ = analysis_result["plate_resultants"]
_ = analysis_result["support_reactions"]
_ = analysis_result["stiffness_checks"]

node_xyz = {{int(node["id"]): np.array([node["x"], node["y"], node["z"]], dtype=float) for node in model["nodes"]}}
node_u = {{int(row["node_id"]): np.array([row["ux"], row["uy"], row["uz"]], dtype=float) for row in analysis_result["node_displacements"]}}
max_u = max(np.linalg.norm(value) for value in node_u.values())
scale = min(100.0, 0.12 * 6.0 / max(max_u, 1.0e-12))
fig = plt.figure(figsize=(8.0, 5.0))
ax = fig.add_subplot(111, projection="3d")
for element in model["elements"]:
    ids = element["node_ids"]
    closed = ids + [ids[0]] if element["type"] == "plate4" else ids
    original = np.vstack([node_xyz[node_id] for node_id in closed])
    deformed = np.vstack([node_xyz[node_id] + scale * node_u[node_id] for node_id in closed])
    ax.plot(original[:, 0], original[:, 1], original[:, 2], color="0.82", lw=0.35)
    ax.plot(deformed[:, 0], deformed[:, 1], deformed[:, 2], color="#0F4D92", lw=0.75)
ax.set_xlabel("X / m")
ax.set_ylabel("Y / m")
ax.set_zlabel("Z / m")
ax.set_title(f"Mixed beam-plate deformation (scale={{scale:.1f}}x)")
fig.tight_layout()
fig.savefig("force_diagram.png", dpi=300, bbox_inches="tight")
plt.close(fig)

print("STRUCTURE_RESULT_JSON:" + json.dumps(analysis_result, ensure_ascii=False))
'''
