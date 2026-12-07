"""站内通知服务

职责：
1. 统一写入入口 `notify()`：任何异常都被吞掉并记日志——通知是附属能力，
   绝不能因为它写失败把用例生成、落库这类主流程带崩。
2. `notify_task_result()`：把工作流最终状态翻译成用户能看懂的通知
   （完成 / 失败 / 待人工审核），并带上可点击的动作。
3. 列表、未读数、已读、清理等查询与状态变更。

文案策略：落库的 title/content 只是中文兜底快照，前端优先用
`kind + params` 按当前语言渲染，保证中英文切换后通知内容也跟随。
"""
from typing import Any, Dict, List, Optional

from utils.logger import get_logger

logger = get_logger(__name__)

# 单用户通知上限，超出后丢弃最旧的，避免 SQLite 单机部署无限膨胀
MAX_PER_USER = 200


class NotificationService:
    """通知读写服务"""

    # ==================== 写入 ====================

    def notify(
        self,
        user_id: str,
        *,
        category: str = "system",
        kind: str = "system.info",
        level: str = "info",
        title: str = "",
        content: str = "",
        params: Optional[Dict[str, Any]] = None,
        action_kind: str = "",
        action_target: str = "",
        task_id: str = "",
    ) -> Optional[Dict[str, Any]]:
        """写一条通知；失败只记日志，不抛异常。"""
        if not user_id:
            return None
        try:
            from data import session_scope
            from data.repositories.notification_repository import NotificationRepository

            with session_scope() as session:
                repo = NotificationRepository(session)
                item = repo.create(
                    user_id,
                    category=category,
                    kind=kind,
                    level=level,
                    title=title,
                    content=content,
                    params=params or {},
                    action_kind=action_kind,
                    action_target=action_target,
                    task_id=task_id,
                )
                repo.prune(user_id, keep=MAX_PER_USER)
                return item.to_dict()
        except Exception as exc:  # noqa: BLE001 - 通知失败不影响主流程
            logger.warning(f"[notification] 写入失败 user={user_id} kind={kind}: {exc}")
            return None

    def notify_task_result(self, user_id: str, status: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """按工作流最终状态写通知；状态未终结（如仍在跑）则不写。"""
        if not user_id or not isinstance(status, dict):
            return None

        task_id = str(status.get("task_id") or "")
        state = str(status.get("status") or "")
        interrupt = status.get("interrupt")
        validation = status.get("validation") or {}

        if state == "completed":
            saved, skipped = _persist_counts(status)
            conflicts = _conflicts(validation)
            invalid = int(validation.get("invalid") or 0)
            has_warning = skipped > 0 or conflicts > 0 or invalid > 0
            params = {
                "saved": saved,
                "skipped": skipped,
                "invalid": invalid,
                "conflicts": conflicts,
            }
            return self._create_once(
                user_id,
                task_id,
                kind="task.completed",
                category="task",
                level="warning" if has_warning else "success",
                title="用例生成完成",
                content=f"共入库 {saved} 条用例" + (f"，{skipped} 条未通过校验未入库" if skipped else ""),
                params=params,
                action_kind="view_cases",
                action_target=task_id,
            )

        if state == "failed":
            code = str(status.get("error_code") or "unknown")
            hint = str(status.get("error_hint") or "")
            title = str(status.get("error_title") or "任务执行失败")
            reason = hint or _first_reason(status) or "请稍后重试"
            return self._create_once(
                user_id,
                task_id,
                kind="task.failed",
                category="task",
                level="error",
                title=title,
                content=reason,
                params={"code": code, "reason": reason},
                action_kind=str(status.get("error_action") or "contact"),
                action_target=task_id,
            )

        if interrupt and state not in ("completed", "failed", "cancelled"):
            return self._create_once(
                user_id,
                task_id,
                kind="task.review",
                category="task",
                level="info",
                title="脑图待审核",
                content="任务已生成测试点脑图，等待你确认后继续生成用例。",
                params={},
                action_kind="review_mindmap",
                action_target=task_id,
            )

        return None

    def _create_once(
        self,
        user_id: str,
        task_id: str,
        *,
        kind: str,
        **kwargs: Any,
    ) -> Optional[Dict[str, Any]]:
        """同一任务同一类型只写一次，避免反复轮询状态导致通知刷屏。"""
        try:
            from data import session_scope
            from data.repositories.notification_repository import NotificationRepository

            with session_scope() as session:
                if NotificationRepository(session).exists_for_task(user_id, task_id, kind):
                    return None
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[notification] 去重检查失败 task={task_id}: {exc}")
        return self.notify(user_id, kind=kind, task_id=task_id, **kwargs)

    # ==================== 查询 ====================

    def list_notifications(
        self,
        user_id: str,
        *,
        only_unread: bool = False,
        limit: int = 20,
        offset: int = 0,
    ) -> Dict[str, Any]:
        from data import session_scope
        from data.repositories.notification_repository import NotificationRepository

        with session_scope() as session:
            repo = NotificationRepository(session)
            items, total = repo.list_for_user(
                user_id, only_unread=only_unread, limit=limit, offset=offset
            )
            return {
                "items": [item.to_dict() for item in items],
                "total": total,
                "unread": repo.unread_count(user_id),
                "limit": limit,
                "offset": offset,
            }

    def unread_count(self, user_id: str) -> int:
        from data import session_scope
        from data.repositories.notification_repository import NotificationRepository

        with session_scope() as session:
            return NotificationRepository(session).unread_count(user_id)

    # ==================== 状态变更 ====================

    def mark_read(self, user_id: str, notification_id: str) -> bool:
        from data import session_scope
        from data.repositories.notification_repository import NotificationRepository

        with session_scope() as session:
            return NotificationRepository(session).mark_read(user_id, notification_id)

    def mark_all_read(self, user_id: str) -> int:
        from data import session_scope
        from data.repositories.notification_repository import NotificationRepository

        with session_scope() as session:
            return NotificationRepository(session).mark_all_read(user_id)

    def delete(self, user_id: str, notification_id: str) -> bool:
        from data import session_scope
        from data.repositories.notification_repository import NotificationRepository

        with session_scope() as session:
            return NotificationRepository(session).delete(user_id, notification_id)

    def clear_read(self, user_id: str) -> int:
        from data import session_scope
        from data.repositories.notification_repository import NotificationRepository

        with session_scope() as session:
            return NotificationRepository(session).clear_read(user_id)


def _persist_counts(status: Dict[str, Any]) -> tuple:
    """从 metrics 里取落库结果（persist_results 节点把 saved / skipped_invalid 平铺在 metric 上）。"""
    for metric in status.get("metrics") or []:
        if not isinstance(metric, dict):
            continue
        if metric.get("node") != "persist_results":
            continue
        detail = metric.get("detail") if isinstance(metric.get("detail"), dict) else metric
        return int(detail.get("saved") or 0), int(detail.get("skipped_invalid") or 0)
    return 0, 0


def _conflicts(validation: Dict[str, Any]) -> int:
    logic = validation.get("logic") or {}
    return int(logic.get("conflict_count") or 0)


def _first_reason(status: Dict[str, Any]) -> str:
    errors: List[Dict[str, Any]] = status.get("errors") or []
    if errors and isinstance(errors[0], dict):
        return str(errors[0].get("reason") or "")
    return ""


_service: Optional[NotificationService] = None


def get_notification_service() -> NotificationService:
    """进程级单例（FastAPI 依赖注入与测试覆盖点）"""
    global _service
    if _service is None:
        _service = NotificationService()
    return _service
