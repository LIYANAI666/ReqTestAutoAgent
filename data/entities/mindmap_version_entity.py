"""
思维导图版本实体

为工作流思维导图提供不可变的历史版本快照，支持：
- 用户在线修改后保存新版本
- 测试点与测试用例的版本级追溯
"""
from typing import Any, Dict
from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, JSON, Integer, Boolean

from data.database import Base


class MindMapVersionEntity(Base):
    """思维导图版本（每次保存产生一条不可变快照）"""
    __tablename__ = "mindmap_versions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    version_id = Column(String(50), unique=True, index=True, nullable=False)
    map_id = Column(String(50), index=True, nullable=False)
    analysis_id = Column(String(50), index=True, nullable=False)
    user_id = Column(String(50), index=True, nullable=False)

    version_no = Column(Integer, nullable=False, default=1)  # 同一 map_id 下递增
    # 结构化数据（主功能/子功能/测试点树），供后端追溯使用
    structure = Column(JSON)
    # 渲染数据（simple-mind-map 的完整 JSON），供前端恢复画布
    map_data = Column(JSON)
    change_summary = Column(Text)
    is_confirmed = Column(Boolean, default=False, nullable=False)  # 用户是否已确认该版本
    created_by = Column(String(50))

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "version_id": self.version_id,
            "map_id": self.map_id,
            "analysis_id": self.analysis_id,
            "user_id": self.user_id,
            "version_no": self.version_no,
            "structure": self.structure,
            "map_data": self.map_data,
            "change_summary": self.change_summary,
            "is_confirmed": self.is_confirmed,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


__all__ = ["MindMapVersionEntity"]
