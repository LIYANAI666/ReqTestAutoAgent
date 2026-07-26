"""
需求数据仓储
"""
from typing import Any, Dict, List, Optional
from datetime import datetime

from data.entities.requirement_entity import RequirementModel
from data.repositories.base import BaseRepository, FilterCondition, VectorRepositoryMixin
from utils.logger import get_logger

logger = get_logger(__name__)


class RequirementRepository(BaseRepository[RequirementModel], VectorRepositoryMixin):
    """
    需求仓储
    
    提供需求数据的CRUD操作和向量搜索
    """
    
    def __init__(self, session, vector_store=None):
        super().__init__(session, RequirementModel)
        self.set_vector_store(vector_store)
    
    def create(self, entity: RequirementModel) -> RequirementModel:
        """
        创建需求
        
        Args:
            entity: 需求实体
        
        Returns:
            创建后的需求
        """
        entity.created_at = datetime.utcnow()
        entity.updated_at = datetime.utcnow()
        
        self._session.add(entity)
        self._safe_flush()
        
        # 添加到向量存储
        if self._vector_store and entity.vector_content:
            self._add_to_vector_store(entity)
        
        return entity
    
    def update(self, entity: RequirementModel) -> RequirementModel:
        """
        更新需求
        
        Args:
            entity: 需求实体
        
        Returns:
            更新后的需求
        """
        entity.updated_at = datetime.utcnow()
        
        self._session.merge(entity)
        self._safe_flush()
        
        return entity
    
    def delete(self, id: Any) -> bool:
        """
        删除需求
        
        Args:
            id: 需求ID
        
        Returns:
            是否删除成功
        """
        entity = self.get_by_id(id)
        if not entity:
            return False
        
        # 从向量存储删除
        if self._vector_store:
            try:
                self._vector_store.delete([entity.requirement_id])
            except Exception as e:
                logger.warning(f"从向量存储删除失败: {str(e)}")
        
        self._session.delete(entity)
        self._safe_flush()
        return True
    
    def get_by_id(self, id: Any) -> Optional[RequirementModel]:
        """
        根据ID获取需求
        
        Args:
            id: 需求ID
        
        Returns:
            需求或None
        """
        return self._session.query(RequirementModel).filter(
            RequirementModel.id == id
        ).first()
    
    def get_by_requirement_id(self, requirement_id: str) -> Optional[RequirementModel]:
        """
        根据需求编号获取需求
        
        Args:
            requirement_id: 需求编号
        
        Returns:
            需求或None
        """
        return self._session.query(RequirementModel).filter(
            RequirementModel.requirement_id == requirement_id
        ).first()
    
    def get_all(self) -> List[RequirementModel]:
        """获取所有需求"""
        return self._session.query(RequirementModel).all()
    
    def get_by_project(self, project_id: str) -> List[RequirementModel]:
        """
        获取项目的所有需求
        
        Args:
            project_id: 项目ID
        
        Returns:
            需求列表
        """
        return self.find([
            FilterCondition("project_id", "eq", project_id),
            FilterCondition("status", "eq", "active")
        ])
    
    def get_by_module(self, module: str) -> List[RequirementModel]:
        """
        获取模块的所有需求
        
        Args:
            module: 模块名称
        
        Returns:
            需求列表
        """
        return self.find([
            FilterCondition("module", "eq", module),
            FilterCondition("status", "eq", "active")
        ])
    
    def search_similar_requirements(
        self,
        query: str,
        top_k: int = 5,
        project_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        搜索相似需求
        
        Args:
            query: 查询文本
            top_k: 返回数量
            project_id: 项目ID过滤
        
        Returns:
            相似需求列表
        """
        filters = None
        if project_id:
            filters = {"project_id": project_id}
        
        return self.search_similar(query, top_k, filters)
    
    def _add_to_vector_store(self, entity: RequirementModel):
        """
        添加到向量存储
        
        Args:
            entity: 需求实体
        """
        if not self._vector_store or not entity.vector_content:
            return
        
        try:
            # 构建向量内容
            text_content = self._build_vector_text(entity)
            
            self._vector_store.add(
                ids=[entity.requirement_id],
                vectors=[entity.vector_content],
                payloads=[{
                    "type": "requirement",
                    "title": entity.title,
                    "content": text_content[:500],
                    "module": entity.module,
                    "project_id": entity.project_id
                }]
            )
        except Exception as e:
            logger.warning(f"添加到向量存储失败: {str(e)}")
    
    def _build_vector_text(self, entity: RequirementModel) -> str:
        """
        构建向量文本
        
        Args:
            entity: 需求实体
        
        Returns:
            文本内容
        """
        parts = [
            entity.title or "",
            entity.content or "",
            entity.summary or ""
        ]
        
        if entity.function_points:
            for fp in entity.function_points:
                if isinstance(fp, dict):
                    parts.append(fp.get("name", ""))
                    parts.append(fp.get("description", ""))
        
        if entity.business_rules:
            for rule in entity.business_rules:
                if isinstance(rule, dict):
                    parts.append(rule.get("description", ""))
        
        return " ".join(filter(None, parts))
    
    def get_statistics(self, project_id: Optional[str] = None) -> Dict[str, Any]:
        """
        获取需求统计
        
        Args:
            project_id: 项目ID
        
        Returns:
            统计数据
        """
        query = self._session.query(RequirementModel)
        
        if project_id:
            query = query.filter(RequirementModel.project_id == project_id)
        
        total = query.count()
        by_module = {}
        by_status = {}
        by_priority = {}
        
        for req in query.all():
            if req.module:
                by_module[req.module] = by_module.get(req.module, 0) + 1
            if req.status:
                by_status[req.status] = by_status.get(req.status, 0) + 1
            if req.priority:
                by_priority[req.priority] = by_priority.get(req.priority, 0) + 1
        
        return {
            "total": total,
            "by_module": by_module,
            "by_status": by_status,
            "by_priority": by_priority
        }