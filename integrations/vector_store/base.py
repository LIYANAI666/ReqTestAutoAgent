"""
向量存储基类
定义向量存储的统一接口
"""
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime

from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class VectorSearchResult:
    """
    向量搜索结果
    
    封装向量检索的结果
    """
    id: str                           # 文档ID
    score: float                      # 相似度得分
    payload: Dict[str, Any]          # 附加数据
    distance: Optional[float] = None # 距离（某些索引返回）
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "score": self.score,
            "payload": self.payload,
            "distance": self.distance
        }


@dataclass
class VectorMetadata:
    """
    向量元数据
    
    存储向量的附加信息
    """
    id: str                           # 唯一标识
    type: str                         # 类型（requirement/testcase/bug）
    title: str                        # 标题
    content: str                      # 内容摘要
    metadata: Dict[str, Any]          # 其他元数据
    created_at: datetime              # 创建时间
    updated_at: datetime              # 更新时间
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "type": self.type,
            "title": self.title,
            "content": self.content,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat()
        }


class BaseVectorStore(ABC):
    """
    向量存储基类
    
    定义向量存储的统一接口，所有向量存储实现必须继承此类
    """
    
    def __init__(
        self,
        dimension: int = 1536,
        metric: str = "cosine",
        **kwargs
    ):
        """
        初始化向量存储
        
        Args:
            dimension: 向量维度
            metric: 距离度量方式（cosine/l2/ip）
            **kwargs: 额外参数
        """
        self.dimension = dimension
        self.metric = metric
        self._initialized = False
    
    @abstractmethod
    def initialize(self) -> bool:
        """
        初始化存储
        
        Returns:
            是否初始化成功
        """
        pass
    
    @abstractmethod
    def add(
        self,
        ids: List[str],
        vectors: List[List[float]],
        payloads: Optional[List[Dict[str, Any]]] = None
    ) -> bool:
        """
        添加向量
        
        Args:
            ids: 向量ID列表
            vectors: 向量列表
            payloads: 附加数据列表
        
        Returns:
            是否添加成功
        """
        pass
    
    @abstractmethod
    def search(
        self,
        query_vector: List[float],
        top_k: int = 5,
        filter_condition: Optional[Dict[str, Any]] = None
    ) -> List[VectorSearchResult]:
        """
        搜索相似向量
        
        Args:
            query_vector: 查询向量
            top_k: 返回数量
            filter_condition: 过滤条件
        
        Returns:
            搜索结果列表
        """
        pass
    
    @abstractmethod
    def delete(self, ids: List[str]) -> bool:
        """
        删除向量
        
        Args:
            ids: 要删除的ID列表
        
        Returns:
            是否删除成功
        """
        pass
    
    @abstractmethod
    def update(
        self,
        ids: List[str],
        vectors: Optional[List[List[float]]] = None,
        payloads: Optional[List[Dict[str, Any]]] = None
    ) -> bool:
        """
        更新向量
        
        Args:
            ids: 向量ID列表
            vectors: 新向量列表
            payloads: 新附加数据列表
        
        Returns:
            是否更新成功
        """
        pass
    
    @abstractmethod
    def get(self, ids: List[str]) -> List[VectorSearchResult]:
        """
        获取向量
        
        Args:
            ids: 向量ID列表
        
        Returns:
            向量列表
        """
        pass
    
    @abstractmethod
    def count(self) -> int:
        """
        获取向量数量
        
        Returns:
            向量数量
        """
        pass
    
    @abstractmethod
    def exists(self, ids: List[str]) -> List[bool]:
        """
        检查向量是否存在
        
        Args:
            ids: 向量ID列表
        
        Returns:
            存在状态列表
        """
        pass
    
    @abstractmethod
    def clear(self) -> bool:
        """
        清空所有向量
        
        Returns:
            是否清空成功
        """
        pass
    
    @abstractmethod
    def save(self, path: str) -> bool:
        """
        保存索引到文件
        
        Args:
            path: 保存路径
        
        Returns:
            是否保存成功
        """
        pass
    
    @abstractmethod
    def load(self, path: str) -> bool:
        """
        从文件加载索引
        
        Args:
            path: 加载路径
        
        Returns:
            是否加载成功
        """
        pass
    
    def is_initialized(self) -> bool:
        """检查是否已初始化"""
        return self._initialized


class VectorStoreFactory:
    """
    向量存储工厂类
    
    根据配置创建相应的向量存储实例
    """
    
    _stores = {
        "faiss": "FAISSVectorStore",
        "chroma": "ChromaVectorStore"
    }
    
    @classmethod
    def create(
        cls,
        store_type: str,
        **kwargs
    ) -> BaseVectorStore:
        """
        创建向量存储实例
        
        Args:
            store_type: 存储类型（faiss/chroma）
            **kwargs: 初始化参数
        
        Returns:
            向量存储实例
        """
        if store_type == "faiss":
            from .faiss_store import FAISSVectorStore
            return FAISSVectorStore(**kwargs)
        elif store_type == "chroma":
            from .chroma_store import ChromaVectorStore
            return ChromaVectorStore(**kwargs)
        else:
            raise ValueError(f"不支持的存储类型: {store_type}")
    
    @classmethod
    def list_supported_types(cls) -> List[str]:
        """列出支持的存储类型"""
        return list(cls._stores.keys())