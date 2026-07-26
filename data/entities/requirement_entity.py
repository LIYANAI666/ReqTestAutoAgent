"""
需求数据模型

对应数据库中的 requirements 表
"""
from typing import Any, Dict
from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, JSON

from data.database import Base


class RequirementModel(Base):
    """需求数据模型"""
    __tablename__ = "requirements"

    # 主键
    id = Column(String(36), primary_key=True, index=True)

    # 基础字段
    requirement_id = Column(String(50), unique=True, index=True, nullable=False)
    title = Column(String(500), nullable=False)
    content = Column(Text)
    summary = Column(Text)

    # 关联字段
    project_id = Column(String(36), index=True)
    module = Column(String(100), index=True)
    version = Column(String(20))
    user_id = Column(String(50), nullable=False, index=True)

    # 功能点和规则（JSON存储）
    function_points = Column(JSON)
    business_rules = Column(JSON)
    exception_scenarios = Column(JSON)
    input_fields = Column(JSON)
    output_fields = Column(JSON)

    # 向量表示
    vector_content = Column(JSON)

    # 元数据
    source = Column(String(50))
    source_path = Column(String(500))
    status = Column(String(20), default="active")
    priority = Column(String(10), default="P2")

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<Requirement {self.requirement_id}: {self.title}>"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "requirement_id": self.requirement_id,
            "title": self.title,
            "content": self.content,
            "summary": self.summary,
            "project_id": self.project_id,
            "module": self.module,
            "version": self.version,
            "user_id": self.user_id,
            "function_points": self.function_points,
            "business_rules": self.business_rules,
            "exception_scenarios": self.exception_scenarios,
            "input_fields": self.input_fields,
            "output_fields": self.output_fields,
            "source": self.source,
            "source_path": self.source_path,
            "status": self.status,
            "priority": self.priority,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }