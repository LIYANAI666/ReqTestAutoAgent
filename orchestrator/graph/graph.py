"""LangGraph 工作流图构建

节点链：
parse_sources → analyze_requirements → generate_test_points
→ human_review_interrupt → normalize_mindmap → analyze_function_hierarchy
→ plan_test_coverage → generate_cases_by_subfunction → validate_cases
→ repair_missing_cases → persist_results
"""
from langgraph.graph import END, START, StateGraph

from orchestrator.graph.nodes import (
    analyze_function_hierarchy,
    analyze_requirements,
    generate_cases_by_subfunction,
    generate_test_points,
    human_review_interrupt,
    normalize_mindmap_node,
    parse_sources,
    persist_results,
    plan_test_coverage,
    repair_missing_cases,
    validate_generated_cases,
)
from orchestrator.graph.state import WorkflowGraphState


def _after_parse(state: WorkflowGraphState) -> str:
    if state.get("status") == "failed":
        return END
    return "analyze_requirements"


def _after_generate(state: WorkflowGraphState) -> str:
    if state.get("status") == "failed":
        return END
    return "human_review_interrupt"


def _after_review(state: WorkflowGraphState) -> str:
    if state.get("status") == "failed":
        return END
    return "normalize_mindmap"


def _after_normalize(state: WorkflowGraphState) -> str:
    if state.get("status") in ("failed", "needs_user_input"):
        return END
    return "analyze_function_hierarchy"


def _after_hierarchy(state: WorkflowGraphState) -> str:
    if state.get("status") in ("failed", "needs_user_input"):
        return END
    return "plan_test_coverage"


def _after_plan(state: WorkflowGraphState) -> str:
    if state.get("status") in ("failed", "needs_user_input"):
        return END
    return "generate_cases_by_subfunction"


def _after_generate_cases(state: WorkflowGraphState) -> str:
    if state.get("status") == "failed":
        return END
    return "validate_cases"


def _after_validate(state: WorkflowGraphState) -> str:
    missing = state.get("missing_points") or []
    repair_round = int(state.get("repair_round") or 0)
    if missing and repair_round < 1:
        return "repair_missing_cases"
    return "persist_results"


def build_workflow_graph():
    """构建未编译的工作流图（编译时再注入 checkpointer）"""
    graph = StateGraph(WorkflowGraphState)

    graph.add_node("parse_sources", parse_sources)
    graph.add_node("analyze_requirements", analyze_requirements)
    graph.add_node("generate_test_points", generate_test_points)
    graph.add_node("human_review_interrupt", human_review_interrupt)
    graph.add_node("normalize_mindmap", normalize_mindmap_node)
    graph.add_node("analyze_function_hierarchy", analyze_function_hierarchy)
    graph.add_node("plan_test_coverage", plan_test_coverage)
    graph.add_node("generate_cases_by_subfunction", generate_cases_by_subfunction)
    graph.add_node("validate_cases", validate_generated_cases)
    graph.add_node("repair_missing_cases", repair_missing_cases)
    graph.add_node("persist_results", persist_results)

    graph.add_edge(START, "parse_sources")
    graph.add_conditional_edges("parse_sources", _after_parse, ["analyze_requirements", END])
    graph.add_edge("analyze_requirements", "generate_test_points")
    graph.add_conditional_edges("generate_test_points", _after_generate, ["human_review_interrupt", END])
    graph.add_edge("human_review_interrupt", "normalize_mindmap")
    graph.add_conditional_edges("normalize_mindmap", _after_normalize, ["analyze_function_hierarchy", END])
    graph.add_conditional_edges("analyze_function_hierarchy", _after_hierarchy, ["plan_test_coverage", END])
    graph.add_conditional_edges("plan_test_coverage", _after_plan, ["generate_cases_by_subfunction", END])
    graph.add_conditional_edges("generate_cases_by_subfunction", _after_generate_cases, ["validate_cases", END])
    graph.add_conditional_edges("validate_cases", _after_validate, ["repair_missing_cases", "persist_results"])
    graph.add_edge("repair_missing_cases", "validate_cases")
    graph.add_edge("persist_results", END)

    return graph
