"""LangGraph 人工审核工作流接口（P3）

与旧 /api/v1/workflow/* 线性链路并行，互不影响。
"""
from typing import Any, Dict, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from api.dependencies import get_current_user_id
from orchestrator.graph.service import GraphWorkflowService, get_graph_service

router = APIRouter(prefix="/api/v1/workflow/graph", tags=["工作流-人工审核"])


class GraphStartRequest(BaseModel):
    requirement_text: str = Field(default="", description="需求文本")
    file_path: str = Field(default="", description="需求文件路径（与 requirement_text 二选一）")
    project_id: str = Field(default="", description="归属项目ID（可选）")
    requirement_id: str = Field(default="", description="归属需求ID（可选）")


class GraphConfirmRequest(BaseModel):
    decision: Literal["confirm", "edit"] = "confirm"
    map_data: Optional[Dict[str, Any]] = Field(default=None, description="用户编辑后的脑图")
    comment: str = Field(default="", description="审核意见")


def _require_task(service: GraphWorkflowService, task_id: str, user_id: str) -> Dict[str, Any]:
    """确认任务存在且属于当前用户；他人的任务一律按不存在处理。"""
    state = service.get_status(task_id)
    if state.get("status") == "not_found":
        raise HTTPException(status_code=404, detail=f"任务不存在: {task_id}")
    if state.get("user_id") and state["user_id"] != user_id:
        raise HTTPException(status_code=404, detail=f"任务不存在: {task_id}")
    return state


@router.post("/start", summary="启动人工审核工作流")
def start_graph_workflow(
    payload: GraphStartRequest,
    user_id: str = Depends(get_current_user_id),
    service: GraphWorkflowService = Depends(get_graph_service),
) -> Dict[str, Any]:
    if not payload.requirement_text.strip() and not payload.file_path.strip():
        raise HTTPException(status_code=400, detail="requirement_text 与 file_path 不能同时为空")

    return service.start(
        requirement_text=payload.requirement_text,
        user_id=user_id,
        file_path=payload.file_path,
        project_id=payload.project_id,
        requirement_id=payload.requirement_id,
    )


@router.get("/{task_id}", summary="查询工作流状态")
def get_graph_workflow(
    task_id: str,
    user_id: str = Depends(get_current_user_id),
    service: GraphWorkflowService = Depends(get_graph_service),
) -> Dict[str, Any]:
    return _require_task(service, task_id, user_id)


@router.post("/{task_id}/confirm", summary="确认为脑图并恢复执行")
def confirm_graph_workflow(
    task_id: str,
    payload: GraphConfirmRequest,
    user_id: str = Depends(get_current_user_id),
    service: GraphWorkflowService = Depends(get_graph_service),
) -> Dict[str, Any]:
    state = _require_task(service, task_id, user_id)
    if state.get("stage") != "mindmap_review":
        raise HTTPException(
            status_code=409,
            detail=f"任务当前阶段为 {state.get('stage')}，无法确认脑图",
        )
    if state.get("status") not in ("awaiting_mindmap_review", "needs_user_input"):
        raise HTTPException(
            status_code=409,
            detail=f"任务当前状态为 {state.get('status')}，无法确认脑图",
        )

    return service.confirm(
        task_id=task_id,
        decision=payload.decision,
        map_data=payload.map_data,
        comment=payload.comment,
    )


@router.post("/{task_id}/cancel", summary="取消任务")
def cancel_graph_workflow(
    task_id: str,
    user_id: str = Depends(get_current_user_id),
    service: GraphWorkflowService = Depends(get_graph_service),
) -> Dict[str, Any]:
    _require_task(service, task_id, user_id)
    return service.cancel(task_id)
