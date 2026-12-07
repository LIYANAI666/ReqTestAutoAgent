"""
项目版本与版本资产数据模型

一个项目下可以有多个版本迭代（V1.0 / V1.1 ...），每个版本存放该轮的
需求文档与 UI 原型图。后续的需求分析、思维导图、测试用例、测试执行
全部挂在版本上，形成「项目 → 版本 → 资产 → 产物」的完整链路。
"""
from typing import Any, Dict
from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String, Text

from data.database import Base


class ProjectVersionEntity(Base):
    """项目版本（一次迭代）"""

    __tablename__ = "project_versions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    version_id = Column(String(50), unique=True, index=True, nullable=False)  # PV-xxxx
    project_id = Column(String(50), index=True, nullable=False)
    name = Column(String(100), nullable=False)   # 展示名，如「V1.0 首版」
    code = Column(String(50))                    # 版本号，如 V1.0
    description = Column(Text)
    status = Column(String(20), default="active")  # active / archived
    sort_order = Column(Integer, default=0)
    user_id = Column(String(50), nullable=False, index=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self) -> str:
        return f"<ProjectVersion {self.version_id}: {self.name}>"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "version_id": self.version_id,
            "project_id": self.project_id,
            "name": self.name,
            "code": self.code,
            "description": self.description,
            "status": self.status,
            "sort_order": self.sort_order,
            "user_id": self.user_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class VersionAssetEntity(Base):
    """版本资产：需求文档或 UI 原型图"""

    __tablename__ = "version_assets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    asset_id = Column(String(50), unique=True, index=True, nullable=False)  # VA-xxxx
    project_id = Column(String(50), index=True, nullable=False)
    version_id = Column(String(50), index=True, nullable=False)
    kind = Column(String(20), nullable=False, default="requirement")  # requirement / prototype
    file_name = Column(String(500), nullable=False)
    file_type = Column(String(20))          # pdf / docx / md / txt / png ...
    file_size = Column(Integer, default=0)
    storage_path = Column(String(500))      # 相对项目根的可读路径
    content_text = Column(Text)             # 文档解析出的纯文本（原型图为空）
    summary = Column(Text)                  # 上传时的简要说明
    user_id = Column(String(50), nullable=False, index=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self) -> str:
        return f"<VersionAsset {self.asset_id}: {self.kind}/{self.file_name}>"

    def to_dict(self, with_text: bool = False) -> Dict[str, Any]:
        data = {
            "id": self.id,
            "asset_id": self.asset_id,
            "project_id": self.project_id,
            "version_id": self.version_id,
            "kind": self.kind,
            "file_name": self.file_name,
            "file_type": self.file_type,
            "file_size": self.file_size,
            "storage_path": self.storage_path,
            "summary": self.summary,
            "has_text": bool(self.content_text),
            "user_id": self.user_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if with_text:
            data["content_text"] = self.content_text or ""
        return data


__all__ = ["ProjectVersionEntity", "VersionAssetEntity"]
