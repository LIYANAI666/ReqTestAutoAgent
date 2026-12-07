"""LangGraph 工作流服务

职责：
1. 管理 SQLite checkpointer（与业务库分离）
2. 启动任务、查询状态、人工确认后恢复执行
3. 输出统一的接口载荷（stage / status / interrupt）
"""
import os
import sqlite3
import uuid
from typing import Any, Dict, List, Optional

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from orchestrator.graph.graph import build_workflow_graph
from orchestrator.graph.state import default_state
from utils.logger import get_logger

logger = get_logger(__name__)

DEFAULT_CHECKPOINT_PATH = os.path.join("data", "graph_checkpoints.db")


class GraphWorkflowService:
    """基于 LangGraph 的人工审核工作流服务"""

    def __init__(self, checkpoint_path: Optional[str] = None):
        self.checkpoint_path = checkpoint_path or os.getenv("GRAPH_CHECKPOINT_DB") or DEFAULT_CHECKPOINT_PATH
        parent = os.path.dirname(self.checkpoint_path)
        if parent:
            os.makedirs(parent, exist_ok=True)

        # check_same_thread=False：FastAPI 同步接口在线程池中执行
        self._conn = sqlite3.connect(self.checkpoint_path, check_same_thread=False)
        self._saver = SqliteSaver(self._conn)
        if hasattr(self._saver, "setup"):
            self._saver.setup()
        self._graph = build_workflow_graph().compile(checkpointer=self._saver)

    # ==================== 对外能力 ====================

    def start(
        self,
        requirement_text: str = "",
        user_id: str = "",
        file_path: str = "",
        project_id: str = "",
        requirement_id: str = "",
    ) -> Dict[str, Any]:
        """启动任务，执行到人工审核中断点后返回"""
        task_id = f"GR-{uuid.uuid4().hex[:12].upper()}"
        state = default_state(task_id, user_id)
        state["requirement_text"] = requirement_text or ""
        state["file_path"] = file_path or ""
        state["project_id"] = project_id or ""
        state["requirement_id"] = requirement_id or ""

        self._graph.invoke(state, self._config(task_id))
        logger.info(f"[graph] 任务已启动并执行到首个人工节点: {task_id}")
        return self._notify(self.get_status(task_id))

    def get_status(self, task_id: str) -> Dict[str, Any]:
        """查询任务状态（不触发执行）"""
        snapshot = self._graph.get_state(self._config(task_id))
        values = dict(snapshot.values or {}) if snapshot else {}
        interrupts = self._extract_interrupts(snapshot)

        if not values:
            return {
                "task_id": task_id,
                "stage": "unknown",
                "status": "not_found",
                "interrupt": None,
                "errors": [],
                "error_code": "",
                "error_title": "",
                "error_hint": "",
                "error_action": "",
                "error_retryable": None,
            }

        plan = values.get("plan") or {}
        errors = values.get("errors", []) or []
        # 顶层错误摘要：前端据此弹「余额不足 / 密钥失效」等针对性提示，
        # 不必自己解析 errors[].reason 里的原始异常文本。
        first_error = errors[0] if errors else {}
        return {
            "task_id": task_id,
            "user_id": values.get("user_id", ""),
            "stage": values.get("stage", ""),
            "status": values.get("status", ""),
            "analysis_id": values.get("analysis_id", ""),
            "map_id": values.get("map_id", ""),
            "mindmap_version_id": values.get("mindmap_version_id", ""),
            "review_decision": values.get("review_decision", ""),
            "error_code": first_error.get("code", ""),
            "error_title": first_error.get("title", ""),
            "error_hint": first_error.get("hint", ""),
            "error_action": first_error.get("action", ""),
            "error_retryable": first_error.get("retryable"),
            "plan_summary": {
                "total_test_points": plan.get("total_test_points", 0),
                "total_estimated_cases": plan.get("total_estimated_cases", 0),
                "methods_summary": plan.get("methods_summary", {}),
            } if plan else {},
            "validation": values.get("validation", {}),
            "next_nodes": list(getattr(snapshot, "next", ()) or ()),
            "interrupt": interrupts[0] if interrupts else None,
            "errors": errors,
            "metrics": values.get("metrics", []),
        }

    def confirm(
        self,
        task_id: str,
        decision: str = "confirm",
        map_data: Optional[Dict[str, Any]] = None,
        comment: str = "",
    ) -> Dict[str, Any]:
        """人工确认（或编辑后确认）并恢复执行"""
        payload = {
            "decision": decision,
            "comment": comment,
        }
        if map_data:
            payload["map_data"] = map_data

        self._graph.invoke(Command(resume=payload), self._config(task_id))
        logger.info(f"[graph] 任务已恢复执行: {task_id}, decision={decision}")
        return self._notify(self.get_status(task_id))

    def cancel(self, task_id: str) -> Dict[str, Any]:
        """取消任务（仅标记状态，不删除 checkpoint，便于追溯）"""
        self._graph.update_state(
            self._config(task_id),
            {"status": "cancelled"},
        )
        return self.get_status(task_id)

    # ==================== 内部工具 ====================

    def _notify(self, status: Dict[str, Any]) -> Dict[str, Any]:
        """按最终状态写站内通知，再把状态原样返回。

        通知属于附属能力：任何异常都只记日志，不能改变接口返回或让任务失败。
        """
        try:
            from services.notification_service import get_notification_service

            get_notification_service().notify_task_result(
                str(status.get("user_id") or ""), status
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[graph] 通知写入跳过: {exc}")
        return status

    @staticmethod
    def _config(task_id: str) -> Dict[str, Any]:
        return {"configurable": {"thread_id": task_id}}

    @staticmethod
    def _extract_interrupts(snapshot: Any) -> List[Any]:
        result: List[Any] = []
        tasks = getattr(snapshot, "tasks", ()) or ()
        for task in tasks:
            for item in getattr(task, "interrupts", ()) or ():
                value = getattr(item, "value", None)
                if value is not None:
                    result.append(value)
        return result


_service_instance: Optional[GraphWorkflowService] = None


def get_graph_service() -> GraphWorkflowService:
    """进程级单例（FastAPI 依赖注入与测试覆盖点）"""
    global _service_instance
    if _service_instance is None:
        _service_instance = GraphWorkflowService()
    return _service_instance
