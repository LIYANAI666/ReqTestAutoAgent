"""自动化测试用例实体

功能用例（test_cases）经过「自动化适用性评估」后，被转化的对象存这里。

设计要点：
- 一个源用例最多保留一条自动化用例（service 层去重），删除后可重建；
- 存 `source_hash`，用于源用例被编辑后检测漂移（drift），支持增量同步；
- 步骤是**结构化动作**（action / target / selector / value / assertion），
  不是可执行脚本。定位器（selector）由测试同学补，缺多少条记在 `needs_locator`。
"""
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Index, Integer, JSON, String, Text

from data.database import Base


class AutomationCaseEntity(Base):
    """自动化测试用例（由功能用例转化而来）"""

    __tablename__ = "automation_cases"

    id = Column(Integer, primary_key=True, autoincrement=True)
    auto_id = Column(String(50), unique=True, index=True, nullable=False)  # AT-0001
    user_id = Column(String(50), nullable=False, index=True)

    # 来源
    source_test_id = Column(String(50), nullable=False, index=True)
    source_case_version = Column(Integer, default=1)   # 转化时源用例的 version
    source_hash = Column(String(64))                   # 转化时源用例内容指纹
    project_id = Column(String(50), index=True)
    version_id = Column(String(50), index=True)

    # 基本属性
    title = Column(String(300), nullable=False)
    framework = Column(String(50), default="playwright-pytest")
    status = Column(String(20), default="draft", nullable=False)  # draft / ready / disabled

    # 评估结论（转化时快照，便于回看为何选中它）
    fitness_score = Column(Integer, default=0)
    fitness_level = Column(String(20), default="medium")
    fitness_reasons = Column(JSON)

    # 自动化规格
    preconditions = Column(JSON)
    variables = Column(JSON)
    steps = Column(JSON)
    assertions = Column(JSON)
    needs_locator = Column(Integer, default=0)

    notes = Column(Text)
    needs_update = Column(Boolean, default=False)
    update_reason = Column(String(500))

    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    __table_args__ = (
        Index("ix_automation_cases_user_project", "user_id", "project_id"),
        Index("ix_automation_cases_user_version", "user_id", "version_id"),
        Index("ix_automation_cases_status", "status"),
    )

    def __repr__(self) -> str:  # pragma: no cover - 调试用
        return f"<AutomationCaseEntity(auto_id={self.auto_id}, source={self.source_test_id})>"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "auto_id": self.auto_id,
            "source_test_id": self.source_test_id,
            "source_case_version": self.source_case_version,
            "source_hash": self.source_hash,
            "project_id": self.project_id,
            "version_id": self.version_id,
            "title": self.title,
            "framework": self.framework,
            "status": self.status,
            "fitness_score": self.fitness_score,
            "fitness_level": self.fitness_level,
            "fitness_reasons": self.fitness_reasons or [],
            "preconditions": self.preconditions or [],
            "variables": self.variables or {},
            "steps": self.steps or [],
            "assertions": self.assertions or [],
            "needs_locator": self.needs_locator or 0,
            "notes": self.notes,
            "needs_update": bool(self.needs_update),
            "update_reason": self.update_reason,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
