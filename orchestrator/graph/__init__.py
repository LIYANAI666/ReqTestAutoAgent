"""LangGraph 工作流包（P3）

与旧 orchestrator 串行链路、workflow_service 线性链路并行存在，互不影响。
"""
from orchestrator.graph.graph import build_workflow_graph

__all__ = ["build_workflow_graph"]
