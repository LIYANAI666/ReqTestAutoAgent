"""
BUG数据仓储
"""
from typing import Any, Dict, List, Optional
from datetime import datetime

from data.entities.bug_entity import BugModel
from data.repositories.base import BaseRepository, FilterCondition, VectorRepositoryMixin
from utils.logger import get_logger

logger = get_logger(__name__)


class BugRepository(BaseRepository[BugModel], VectorRepositoryMixin):
    """
    BUG仓储
    
    提供BUG数据的CRUD操作和向量搜索
    """
    
    def __init__(self, session, vector_store=None):
        super().__init__(session, BugModel)
        self.set_vector_store(vector_store)
    
    def create(self, entity: BugModel) -> BugModel:
        """创建BUG"""
        entity.created_at = datetime.utcnow()
        entity.updated_at = datetime.utcnow()
        
        self._session.add(entity)
        self._safe_flush()
        
        if self._vector_store and entity.vector_content:
            self._add_to_vector_store(entity)
        
        return entity
    
    def update(self, entity: BugModel) -> BugModel:
        """更新BUG"""
        entity.updated_at = datetime.utcnow()
        
        self._session.merge(entity)
        self._safe_flush()
        
        return entity
    
    def delete(self, id: Any) -> bool:
        """删除BUG"""
        entity = self.get_by_id(id)
        if not entity:
            return False
        
        if self._vector_store:
            try:
                self._vector_store.delete([entity.bug_id])
            except Exception as e:
                logger.warning(f"从向量存储删除失败: {str(e)}")
        
        self._session.delete(entity)
        self._safe_flush()
        return True
    
    def get_by_id(self, id: Any) -> Optional[BugModel]:
        """根据ID获取BUG"""
        return self._session.query(BugModel).filter(
            BugModel.id == id
        ).first()
    
    def get_by_bug_id(self, bug_id: str) -> Optional[BugModel]:
        """根据BUG编号获取BUG"""
        return self._session.query(BugModel).filter(
            BugModel.bug_id == bug_id
        ).first()
    
    def get_all(self) -> List[BugModel]:
        """获取所有BUG"""
        return self._session.query(BugModel).all()
    
    def get_by_module(self, module: str) -> List[BugModel]:
        """获取模块的所有BUG"""
        return self.find([FilterCondition("module", "eq", module)])
    
    def get_by_severity(self, severity: str) -> List[BugModel]:
        """获取指定严重程度的BUG"""
        return self.find([FilterCondition("severity", "eq", severity)])
    
    def get_by_status(self, status: str) -> List[BugModel]:
        """获取指定状态的BUG"""
        return self.find([FilterCondition("status", "eq", status)])
    
    def get_open_bugs(self) -> List[BugModel]:
        """获取所有未关闭的BUG"""
        return self.find([FilterCondition("status", "ne", "closed")])
    
    def get_closed_bugs(self) -> List[BugModel]:
        """获取所有已关闭的BUG"""
        return self.find([FilterCondition("status", "eq", "closed")])
    
    def get_by_requirement(self, requirement_id: str) -> List[BugModel]:
        """获取需求关联的所有BUG"""
        return self.find([FilterCondition("requirement_id", "eq", requirement_id)])
    
    def search_similar_bugs(
        self,
        query: str,
        top_k: int = 5,
        project_id: Optional[str] = None,
        severity: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        搜索相似BUG
        
        Args:
            query: 查询文本
            top_k: 返回数量
            project_id: 项目ID过滤
            severity: 严重程度过滤
        
        Returns:
            相似BUG列表
        """
        filters = {}
        if project_id:
            filters["project_id"] = project_id
        if severity:
            filters["severity"] = severity
        
        return self.search_similar(query, top_k, filters if filters else None)
    
    def _add_to_vector_store(self, entity: BugModel):
        """添加到向量存储"""
        if not self._vector_store or not entity.vector_content:
            return
        
        try:
            text_content = self._build_vector_text(entity)
            
            self._vector_store.add(
                ids=[entity.bug_id],
                vectors=[entity.vector_content],
                payloads=[{
                    "type": "bug",
                    "title": entity.title,
                    "module": entity.module,
                    "bug_type": entity.bug_type,
                    "severity": entity.severity,
                    "status": entity.status,
                    "content": text_content[:500]
                }]
            )
        except Exception as e:
            logger.warning(f"添加到向量存储失败: {str(e)}")
    
    def _build_vector_text(self, entity: BugModel) -> str:
        """构建向量文本"""
        parts = [
            entity.title or "",
            entity.description or "",
            entity.module or "",
            entity.root_cause or ""
        ]
        
        if entity.reproduction_steps:
            parts.extend(entity.reproduction_steps)
        
        return " ".join(filter(None, parts))
    
    def get_statistics(self, project_id: Optional[str] = None) -> Dict[str, Any]:
        """获取BUG统计"""
        query = self._session.query(BugModel)
        
        if project_id:
            query = query.filter(BugModel.project_id == project_id)
        
        total = query.count()
        
        by_severity = {}
        by_type = {}
        by_status = {}
        by_module = {}
        
        open_count = 0
        closed_count = 0
        
        for bug in query.all():
            if bug.severity:
                by_severity[bug.severity] = by_severity.get(bug.severity, 0) + 1
            if bug.bug_type:
                by_type[bug.bug_type] = by_type.get(bug.bug_type, 0) + 1
            if bug.module:
                by_module[bug.module] = by_module.get(bug.module, 0) + 1
            if bug.status == "closed":
                closed_count += 1
            else:
                open_count += 1
        
        return {
            "total": total,
            "open": open_count,
            "closed": closed_count,
            "by_severity": by_severity,
            "by_type": by_type,
            "by_module": by_module
        }
    
    def resolve_bug(self, id: Any) -> bool:
        """
        解决BUG
        
        Args:
            id: BUG ID
        
        Returns:
            是否成功
        """
        entity = self.get_by_id(id)
        if not entity:
            return False
        
        entity.status = "resolved"
        entity.resolved_at = datetime.utcnow()
        entity.updated_at = datetime.utcnow()
        
        self._session.merge(entity)
        self._safe_flush()
        return True
    
    def close_bug(self, id: Any) -> bool:
        """
        关闭BUG
        
        Args:
            id: BUG ID
        
        Returns:
            是否成功
        """
        entity = self.get_by_id(id)
        if not entity:
            return False
        
        entity.status = "closed"
        entity.updated_at = datetime.utcnow()
        
        self._session.merge(entity)
        self._safe_flush()
        return True