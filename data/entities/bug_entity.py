"""
BUG数据模型

对应数据库中的 bugs 表
"""
from typing import Any, Dict
from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, JSON

from data.database import Base


class BugModel(Base):
    """BUG数据模型"""
    __tablename__ = "bugs"

    # 主键
    id = Column(String(36), primary_key=True, index=True)

    # 基础字段
    bug_id = Column(String(50), unique=True, index=True, nullable=False)
    title = Column(String(500), nullable=False)
    description = Column(Text)
    module = Column(String(100), index=True)

    # 关联字段
    requirement_id = Column(String(36), index=True)
    project_id = Column(String(36), index=True)
    user_id = Column(String(50), nullable=False, index=True)

    # BUG类型和严重程度
    bug_type = Column(String(30), index=True)
    severity = Column(String(20), index=True)

    # 状态
    status = Column(String(20), default="open", index=True)

    # 复现步骤
    reproduction_steps = Column(JSON)

    # 根因分析
    root_cause = Column(Text)

    # 向量表示
    vector_content = Column(JSON)

    # 关联测试用例
    related_test_cases = Column(JSON)

    # 元数据
    reporter = Column(String(100))
    assignee = Column(String(100))
    tags = Column(JSON)

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    resolved_at = Column(DateTime)

    def __repr__(self):
        return f"<Bug {self.bug_id}: {self.title}>"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "bug_id": self.bug_id,
            "title": self.title,
            "description": self.description,
            "module": self.module,
            "requirement_id": self.requirement_id,
            "project_id": self.project_id,
            "user_id": self.user_id,
            "bug_type": self.bug_type,
            "severity": self.severity,
            "status": self.status,
            "reproduction_steps": self.reproduction_steps,
            "root_cause": self.root_cause,
            "related_test_cases": self.related_test_cases,
            "reporter": self.reporter,
            "assignee": self.assignee,
            "tags": self.tags,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None
        }