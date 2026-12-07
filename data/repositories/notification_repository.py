"""站内通知数据访问层"""
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Sequence, Tuple

from sqlalchemy.orm import Session

from data.entities.notification_entity import NotificationEntity


class NotificationRepository:
    """通知读写。

    所有查询都强制带 user_id，避免越权读到他人通知（与工作流任务的隔离口径一致）。
    """

    def __init__(self, session: Session):
        self.session = session

    # ==================== 写入 ====================

    def create(
        self,
        user_id: str,
        *,
        category: str = "system",
        kind: str = "system.info",
        level: str = "info",
        title: str = "",
        content: str = "",
        params: Optional[Dict] = None,
        action_kind: str = "",
        action_target: str = "",
        task_id: str = "",
    ) -> NotificationEntity:
        item = NotificationEntity(
            id=str(uuid.uuid4()),
            user_id=user_id,
            category=category,
            kind=kind,
            level=level,
            title=title[:200],
            content=content or "",
            params=params or {},
            action_kind=action_kind or "",
            action_target=action_target or "",
            task_id=task_id or "",
            is_read=False,
            created_at=datetime.now(),
        )
        self.session.add(item)
        self.session.commit()
        return item

    # ==================== 读取 ====================

    def list_for_user(
        self,
        user_id: str,
        *,
        only_unread: bool = False,
        limit: int = 20,
        offset: int = 0,
    ) -> Tuple[List[NotificationEntity], int]:
        query = self.session.query(NotificationEntity).filter(
            NotificationEntity.user_id == user_id
        )
        if only_unread:
            query = query.filter(NotificationEntity.is_read == False)  # noqa: E712

        total = query.count()
        items = (
            query.order_by(NotificationEntity.created_at.desc(), NotificationEntity.id.desc())
            .offset(max(offset, 0))
            .limit(max(1, min(limit, 100)))
            .all()
        )
        return items, total

    def unread_count(self, user_id: str) -> int:
        return (
            self.session.query(NotificationEntity)
            .filter(
                NotificationEntity.user_id == user_id,
                NotificationEntity.is_read == False,  # noqa: E712
            )
            .count()
        )

    def exists_for_task(self, user_id: str, task_id: str, kind: str) -> bool:
        """同一任务同一类型只通知一次（例如反复查询状态不重复堆积）。"""
        if not task_id:
            return False
        return (
            self.session.query(NotificationEntity.id)
            .filter(
                NotificationEntity.user_id == user_id,
                NotificationEntity.task_id == task_id,
                NotificationEntity.kind == kind,
            )
            .first()
            is not None
        )

    def get(self, user_id: str, notification_id: str) -> Optional[NotificationEntity]:        return (
            self.session.query(NotificationEntity)
            .filter(
                NotificationEntity.user_id == user_id,
                NotificationEntity.id == notification_id,
            )
            .first()
        )

    # ==================== 状态变更 ====================

    def mark_read(self, user_id: str, notification_id: str) -> bool:
        item = self.get(user_id, notification_id)
        if not item:
            return False
        if not item.is_read:
            item.is_read = True
            item.read_at = datetime.now()
            self.session.commit()
        return True

    def mark_read_many(self, user_id: str, notification_ids: Sequence[str]) -> int:
        ids = [str(i) for i in notification_ids if i]
        if not ids:
            return 0
        now = datetime.now()
        count = (
            self.session.query(NotificationEntity)
            .filter(
                NotificationEntity.user_id == user_id,
                NotificationEntity.id.in_(ids),
                NotificationEntity.is_read == False,  # noqa: E712
            )
            .update({"is_read": True, "read_at": now}, synchronize_session=False)
        )
        self.session.commit()
        return int(count or 0)

    def mark_all_read(self, user_id: str) -> int:
        now = datetime.now()
        count = (
            self.session.query(NotificationEntity)
            .filter(
                NotificationEntity.user_id == user_id,
                NotificationEntity.is_read == False,  # noqa: E712
            )
            .update({"is_read": True, "read_at": now}, synchronize_session=False)
        )
        self.session.commit()
        return int(count or 0)

    def delete(self, user_id: str, notification_id: str) -> bool:
        item = self.get(user_id, notification_id)
        if not item:
            return False
        self.session.delete(item)
        self.session.commit()
        return True

    def clear_read(self, user_id: str) -> int:
        count = (
            self.session.query(NotificationEntity)
            .filter(
                NotificationEntity.user_id == user_id,
                NotificationEntity.is_read == True,  # noqa: E712
            )
            .delete(synchronize_session=False)
        )
        self.session.commit()
        return int(count or 0)

    def prune(self, user_id: str, keep: int = 200) -> int:
        """只保留最近 keep 条，防止单用户通知无限膨胀（SQLite 单机部署需要）。"""
        stale_ids = [
            row[0]
            for row in self.session.query(NotificationEntity.id)
            .filter(NotificationEntity.user_id == user_id)
            .order_by(NotificationEntity.created_at.desc(), NotificationEntity.id.desc())
            .offset(max(keep, 1))
            .all()
        ]
        if not stale_ids:
            return 0
        count = (
            self.session.query(NotificationEntity)
            .filter(NotificationEntity.id.in_(stale_ids))
            .delete(synchronize_session=False)
        )
        self.session.commit()
        return int(count or 0)
