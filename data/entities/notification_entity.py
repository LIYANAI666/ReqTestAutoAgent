"""站内通知实体

设计要点：
1. **文案不落死中文**：`kind` + `params` 是结构化信息，前端按当前语言渲染；
   `title` / `content` 只是兜底快照（未知 kind 或前端无对应词条时使用）。
2. **动作不落前端路由逻辑**：后端只给 `action_kind`（语义）与 `action_target`
   （路由目标，如任务 ID），路由映射放前端，避免后端硬编码前端路径。
3. 通知写入失败绝不能影响业务主流程，`services/notification_service.py` 内部吞异常。
"""
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Integer, JSON, String, Text

from data.database import Base


class NotificationEntity(Base):
    """用户站内通知"""

    __tablename__ = "notifications"

    id = Column(String(36), primary_key=True)
    user_id = Column(String(50), nullable=False, index=True)

    # 业务分类：task（任务）/ quality（质量）/ bug（缺陷）/ system（系统）
    category = Column(String(20), nullable=False, default="system")
    # 语义类型，前端据此选图标与文案模板，如 task.completed
    kind = Column(String(40), nullable=False, default="system.info")
    # 级别：info / success / warning / error
    level = Column(String(20), nullable=False, default="info")

    title = Column(String(200), nullable=False, default="")
    content = Column(Text, default="")
    # 渲染用参数（条数、错误码等），前端做占位符替换
    params = Column(JSON, default=dict)

    # 动作：语义 + 目标（任务 ID / 用例 ID 等），前端映射成路由
    action_kind = Column(String(30), default="")
    action_target = Column(String(200), default="")

    task_id = Column(String(60), index=True, default="")

    is_read = Column(Boolean, nullable=False, default=False, index=True)
    created_at = Column(DateTime, default=datetime.now, index=True)
    read_at = Column(DateTime)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "category": self.category,
            "kind": self.kind,
            "level": self.level,
            "title": self.title,
            "content": self.content or "",
            "params": self.params or {},
            "action_kind": self.action_kind or "",
            "action_target": self.action_target or "",
            "task_id": self.task_id or "",
            "is_read": bool(self.is_read),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "read_at": self.read_at.isoformat() if self.read_at else None,
        }
