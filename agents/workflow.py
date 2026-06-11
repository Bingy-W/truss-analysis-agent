"""
LangGraph工作流状态机定义
"""
from typing import TypedDict, List, Dict, Any, Optional
from langgraph.graph import StateGraph, END
from langchain_core.messages import BaseMessage


class StructuralAnalysisState(TypedDict):
    """杆系结构分析状态"""
    # 用户输入
    user_input: str
    messages: List[BaseMessage]
    
    # 问题解析结果
    parsed_problem: Optional[Dict[str, Any]]  # {nodes, members, loads, supports}
    parsed_validation: Optional[Dict[str, Any]]
    model_draft: Optional[Dict[str, Any]]
    completeness_diagnostic: Optional[Dict[str, Any]]
    clarification_needed: bool
    clarification_message: str
    clarification_questions: List[str]
    
    # 求解方案
    solution_plan: Optional[Dict[str, Any]]
    
    # 理论推导
    derivation: Optional[Dict[str, Any]]  # {steps, latex, equations}
    derivation_validation: Optional[Dict[str, Any]]
    
    # 代码生成
    generated_code: Optional[str]
    generated_code_validation: Optional[Dict[str, Any]]
    
    # 执行结果
    execution_result: Optional[Dict[str, Any]]  # {success, output, error, figures}
    
    # 验证结果
    verification: Optional[Dict[str, Any]]  # {passed, feedback, errors}
    
    # 最终报告
    report: Optional[str]
    report_path: Optional[str]
    
    # 控制流
    retry_count: int
    error_feedback: Optional[Any]
    current_step: str


def create_structural_analysis_workflow(llm, max_retries: int = 2):
    """
    创建杆系结构分析工作流
    
    Args:
        llm: 语言模型实例
        
    Returns:
        编译后的StateGraph工作流
    """
    from .nodes.parse_node import parse_problem_node
    from .nodes.plan_node import plan_solution_node
    from .nodes.derive_node import derive_equations_node
    from .nodes.generate_code_node import generate_code_node
    from .nodes.execute_node import execute_code_node
    from .nodes.verify_node import verify_results_node
    from .nodes.report_node import generate_report_node
    from .nodes.clarify_node import handle_clarification_node
    
    # 创建状态图
    workflow = StateGraph(StructuralAnalysisState)
    
    # 添加节点
    workflow.add_node("parse_problem", lambda state: parse_problem_node(state, llm))
    workflow.add_node("handle_clarification", lambda state: handle_clarification_node(state, llm))
    workflow.add_node("plan_solution", lambda state: plan_solution_node(state, llm))
    workflow.add_node("derive_equations", lambda state: derive_equations_node(state, llm))
    workflow.add_node("generate_code", lambda state: generate_code_node(state, llm))
    workflow.add_node("execute_code", lambda state: execute_code_node(state))
    workflow.add_node("verify_results", lambda state: verify_results_node(state, llm))
    workflow.add_node("generate_report", lambda state: generate_report_node(state, llm))
    
    # 设置入口点
    workflow.set_entry_point("parse_problem")
    
    # 定义条件路由函数
    def check_clarification(state: StructuralAnalysisState) -> str:
        """检查是否需要澄清"""
        if state.get("clarification_needed", False):
            return "clarify"
        return "plan"
    
    def check_verification(state: StructuralAnalysisState) -> str:
        """检查验证结果"""
        verification = state.get("verification", {})
        if verification.get("passed", False):
            return "report"
        
        # 检查重试次数
        retry_count = state.get("retry_count", 0)
        if retry_count >= max_retries:
            # 超过重试次数，仍然生成报告但标注错误
            return "report"
        
        return "retry"
    
    # 添加边
    workflow.add_conditional_edges(
        "parse_problem",
        check_clarification,
        {
            "clarify": "handle_clarification",
            "plan": "plan_solution"
        }
    )
    
    workflow.add_edge("handle_clarification", END)  # 需要用户输入，暂停
    workflow.add_edge("plan_solution", "derive_equations")
    workflow.add_edge("derive_equations", "generate_code")
    workflow.add_edge("generate_code", "execute_code")
    workflow.add_edge("execute_code", "verify_results")
    
    workflow.add_conditional_edges(
        "verify_results",
        check_verification,
        {
            "report": "generate_report",
            "retry": "plan_solution"  # 重新规划求解
        }
    )
    
    workflow.add_edge("generate_report", END)
    
    # 编译工作流
    return workflow.compile()


# Backward-compatible alias for existing imports.
TrussAnalysisState = StructuralAnalysisState
create_truss_analysis_workflow = create_structural_analysis_workflow
