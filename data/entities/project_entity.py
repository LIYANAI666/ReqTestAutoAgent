"""
项目数据模型

对应数据库中的 projects 表
"""
from typing import Any, Dict
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime

from data.database import Base


class ProjectEntity(Base):
    """项目实体"""
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(String(50), unique=True, index=True, nullable=False)  # 如 PRJ-001
    name = Column(String(200), nullable=False)
    description = Column(Text)
    user_id = Column(String(50), nullable=False, index=True)
    status = Column(String(20), default="active")

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<Project {self.project_id}: {self.name}>"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "name": self.name,
            "description": self.description,
            "user_id": self.user_id,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }