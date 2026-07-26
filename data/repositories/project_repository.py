"""
项目数据仓储
"""
from typing import List, Optional, Any
from datetime import datetime

from data.entities.project_entity import ProjectEntity
from data.repositories.base import BaseRepository
from utils.logger import get_logger

logger = get_logger(__name__)


class ProjectRepository(BaseRepository[ProjectEntity]):
    """项目仓储"""

    def __init__(self, session):
        super().__init__(session, ProjectEntity)

    def create(self, entity: ProjectEntity) -> ProjectEntity:
        """创建项目"""
        entity.created_at = datetime.utcnow()
        entity.updated_at = datetime.utcnow()
        self._session.add(entity)
        self._safe_flush()
        return entity

    def update(self, entity: ProjectEntity) -> ProjectEntity:
        """更新项目"""
        entity.updated_at = datetime.utcnow()
        self._session.merge(entity)
        self._safe_flush()
        return entity

    def delete(self, id: Any) -> bool:
        """删除项目"""
        entity = self.get_by_id(id)
        if not entity:
            return False
        self._session.delete(entity)
        self._safe_flush()
        return True

    def get_by_id(self, id: Any) -> Optional[ProjectEntity]:
        """根据主键ID获取项目"""
        return self._session.query(ProjectEntity).filter(
            ProjectEntity.id == id
        ).first()

    def get_all(self) -> List[ProjectEntity]:
        """获取所有项目"""
        return self._session.query(ProjectEntity).all()

    def find_by_project_id(self, project_id: str) -> Optional[ProjectEntity]:
        """根据项目ID查询"""
        return self._session.query(ProjectEntity).filter(
            ProjectEntity.project_id == project_id
        ).first()

    def find_by_user(self, user_id: str) -> List[ProjectEntity]:
        """根据用户ID查询所有项目"""
        return self._session.query(ProjectEntity).filter(
            ProjectEntity.user_id == user_id
        ).order_by(ProjectEntity.updated_at.desc()).all()