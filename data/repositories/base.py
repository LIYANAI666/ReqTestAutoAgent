"""
Repository基类
定义数据仓储的统一接口
"""
from abc import ABC, abstractmethod
from typing import Any, Dict, Generic, List, Optional, TypeVar, Type, Optional
from dataclasses import dataclass
from datetime import datetime
import time

from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func
from sqlalchemy.exc import OperationalError

from data.database import Base
from utils.logger import get_logger

logger = get_logger(__name__)

# 泛型类型
T = TypeVar("T", bound=Base)


@dataclass
class FilterCondition:
    """
    过滤条件
    
    用于构建查询过滤条件
    """
    field: str                          # 字段名
    operator: str                       # 操作符（eq/ne/gt/gte/lt/lte/like/in_/between）
    value: Any                          # 值


@dataclass
class PageResult:
    """
    分页结果
    
    封装分页查询结果
    """
    items: List[Any]                    # 数据列表
    total: int                         # 总数
    page: int                          # 当前页
    page_size: int                     # 每页大小
    total_pages: int                   # 总页数
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "items": self.items,
            "total": self.total,
            "page": self.page,
            "page_size": self.page_size,
            "total_pages": self.total_pages
        }


class BaseRepository(ABC, Generic[T]):
    """
    数据仓储基类
    
    定义数据仓储的统一接口，所有数据仓储必须继承此类
    
    Type Parameters:
        T: 数据模型类型
    """
    
    def __init__(self, session: Session, model: Type[T]):
        """
        初始化仓储
        
        Args:
            session: 数据库会话
            model: 数据模型类
        """
        self._session = session
        self._model = model
    
    def _safe_flush(self, max_retries: int = 5, base_delay: float = 0.1):
        """带重试的安全flush，兼容SQLite并发写入冲突"""
        for attempt in range(max_retries):
            try:
                Session.flush(self._session)
                return
            except OperationalError as e:
                self._session.rollback()
                if "database is locked" in str(e).lower() and attempt < max_retries - 1:
                    logger.warning(f"SQLite flush冲突，重试 {attempt + 1}/{max_retries}")
                    time.sleep(base_delay * (attempt + 1))
                    continue
                raise
            except Exception:
                self._session.rollback()
                raise
    
    def _safe_commit(self, max_retries: int = 5, base_delay: float = 0.1):
        """带重试的安全提交，兼容SQLite并发写入冲突"""
        for attempt in range(max_retries):
            try:
                self._session.commit()
                return
            except OperationalError as e:
                self._session.rollback()
                if "database is locked" in str(e).lower() and attempt < max_retries - 1:
                    logger.warning(f"SQLite提交冲突，重试 {attempt + 1}/{max_retries}")
                    time.sleep(base_delay * (attempt + 1))
                    continue
                raise
            except Exception:
                self._session.rollback()
                raise
    
    @abstractmethod
    def create(self, entity: T) -> T:
        """
        创建实体
        
        Args:
            entity: 要创建的实体
        
        Returns:
            创建后的实体
        """
        pass
    
    @abstractmethod
    def update(self, entity: T) -> T:
        """
        更新实体
        
        Args:
            entity: 要更新的实体
        
        Returns:
            更新后的实体
        """
        pass
    
    @abstractmethod
    def delete(self, id: Any) -> bool:
        """
        删除实体
        
        Args:
            id: 实体ID
        
        Returns:
            是否删除成功
        """
        pass
    
    @abstractmethod
    def get_by_id(self, id: Any) -> Optional[T]:
        """
        根据ID获取实体
        
        Args:
            id: 实体ID
        
        Returns:
            实体或None
        """
        pass
    
    @abstractmethod
    def get_all(self) -> List[T]:
        """
        获取所有实体
        
        Returns:
            实体列表
        """
        pass
    
    def _apply_filters(self, query, filters: List[FilterCondition]):
        """
        应用过滤条件
        
        Args:
            query: 查询对象
            filters: 过滤条件列表
        
        Returns:
            应用过滤后的查询对象
        """
        for f in filters:
            field = getattr(self._model, f.field, None)
            if field is None:
                continue
            
            if f.operator == "eq":
                query = query.filter(field == f.value)
            elif f.operator == "ne":
                query = query.filter(field != f.value)
            elif f.operator == "gt":
                query = query.filter(field > f.value)
            elif f.operator == "gte":
                query = query.filter(field >= f.value)
            elif f.operator == "lt":
                query = query.filter(field < f.value)
            elif f.operator == "lte":
                query = query.filter(field <= f.value)
            elif f.operator == "like":
                query = query.filter(field.like(f"%{f.value}%"))
            elif f.operator == "in_":
                query = query.filter(field.in_(f.value))
            elif f.operator == "between":
                query = query.filter(field.between(f.value[0], f.value[1]))
        
        return query
    
    def _apply_ordering(self, query, order_by: Optional[List[Dict[str, str]]] = None):
        """
        应用排序
        
        Args:
            query: 查询对象
            order_by: 排序规则 [{"field": "created_at", "direction": "desc"}]
        
        Returns:
            应用排序后的查询对象
        """
        if not order_by:
            return query
        
        for order in order_by:
            field = getattr(self._model, order.get("field", ""), None)
            if field is None:
                continue
            
            direction = order.get("direction", "asc")
            if direction.lower() == "desc":
                query = query.order_by(field.desc())
            else:
                query = query.order_by(field.asc())
        
        return query
    
    def find(
        self,
        filters: Optional[List[FilterCondition]] = None,
        order_by: Optional[List[Dict[str, str]]] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None
    ) -> List[T]:
        """
        查询实体
        
        Args:
            filters: 过滤条件
            order_by: 排序规则
            limit: 限制数量
            offset: 偏移量
        
        Returns:
            实体列表
        """
        query = self._session.query(self._model)
        
        if filters:
            query = self._apply_filters(query, filters)
        
        if order_by:
            query = self._apply_ordering(query, order_by)
        
        if offset is not None:
            query = query.offset(offset)
        
        if limit is not None:
            query = query.limit(limit)
        
        return query.all()
    
    def count(self, filters: Optional[List[FilterCondition]] = None) -> int:
        """
        统计数量
        
        Args:
            filters: 过滤条件
        
        Returns:
            数量
        """
        query = self._session.query(func.count(self._model.id))
        
        if filters:
            query = self._apply_filters(query, filters)
        
        return query.scalar() or 0
    
    def paginate(
        self,
        page: int = 1,
        page_size: int = 20,
        filters: Optional[List[FilterCondition]] = None,
        order_by: Optional[List[Dict[str, str]]] = None
    ) -> PageResult:
        """
        分页查询
        
        Args:
            page: 页码
            page_size: 每页大小
            filters: 过滤条件
            order_by: 排序规则
        
        Returns:
            分页结果
        """
        total = self.count(filters)
        total_pages = (total + page_size - 1) // page_size
        
        offset = (page - 1) * page_size
        items = self.find(filters, order_by, limit=page_size, offset=offset)
        
        return PageResult(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages
        )
    
    def exists(self, id: Any) -> bool:
        """
        检查实体是否存在
        
        Args:
            id: 实体ID
        
        Returns:
            是否存在
        """
        query = self._session.query(self._model.id).filter(self._model.id == id)
        return self._session.query(query.exists()).scalar()
    
    def bulk_create(self, entities: List[T]) -> List[T]:
        """
        批量创建
        
        Args:
            entities: 实体列表
        
        Returns:
            创建后的实体列表
        """
        self._session.bulk_save_objects(entities)
        self._safe_flush()
        return entities
    
    def bulk_delete(self, ids: List[Any]) -> int:
        """
        批量删除
        
        Args:
            ids: ID列表
        
        Returns:
            删除数量
        """
        count = self._session.query(self._model).filter(
            self._model.id.in_(ids)
        ).delete(synchronize_session=False)
        self._safe_flush()
        return count


class VectorRepositoryMixin(ABC):
    """
    向量仓储混入类
    
    为Repository添加向量存储功能
    """
    
    def __init__(self, vector_store=None):
        """
        初始化
        
        Args:
            vector_store: 向量存储实例
        """
        self._vector_store = vector_store
    
    def set_vector_store(self, vector_store):
        """设置向量存储"""
        self._vector_store = vector_store
    
    def search_similar(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        搜索相似内容
        
        Args:
            query: 查询文本
            top_k: 返回数量
            filters: 过滤条件
        
        Returns:
            相似结果列表
        """
        if not self._vector_store:
            logger.warning("向量存储未设置，无法搜索")
            return []
        
        results = self._vector_store.search(query, top_k, filters)
        return [
            {
                "id": r.id,
                "score": r.score,
                "payload": r.payload
            }
            for r in results
        ]