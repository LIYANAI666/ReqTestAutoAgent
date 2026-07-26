"""
Chroma向量存储实现
轻量级向量数据库，适合原型和小规模应用
"""
from typing import Any, Dict, List, Optional
import os
from datetime import datetime

# 延迟导入 chromadb，避免在模块导入时触发 sqlite3 版本检查
_chromadb = None
_Settings = None

def _get_chromadb():
    """延迟导入 chromadb"""
    global _chromadb, _Settings
    if _chromadb is None:
        try:
            import chromadb
            from chromadb.config import Settings
            _chromadb = chromadb
            _Settings = Settings
        except ImportError as e:
            raise ImportError(f"无法导入chromadb: {str(e)}")
    return _chromadb, _Settings

from .base import BaseVectorStore, VectorSearchResult
from utils.logger import get_logger

logger = get_logger(__name__)


class ChromaVectorStore(BaseVectorStore):
    """
    Chroma向量存储
    
    轻量级的向量数据库，适合原型开发和小规模应用
    基于SQLite存储，支持持久化
    """
    
    def __init__(
        self,
        dimension: int = 1536,
        metric: str = "cosine",
        persist_directory: str = "./data/chroma",
        collection_name: str = "default",
        **kwargs
    ):
        """
        初始化Chroma向量存储
        
        Args:
            dimension: 向量维度
            metric: 距离度量（cosine/l2/ip）
            persist_directory: 持久化目录
            collection_name: 集合名称
            **kwargs: 额外参数
        """
        super().__init__(dimension, metric)
        self.persist_directory = persist_directory
        self.collection_name = collection_name
        self._client = None
        self._collection = None
        self._initialized = False
    
    def initialize(self) -> bool:
        """
        初始化Chroma客户端
        
        Returns:
            是否初始化成功
        """
        try:
            # 延迟导入 chromadb
            chromadb, Settings = _get_chromadb()
            
            # 确保目录存在
            os.makedirs(self.persist_directory, exist_ok=True)
            
            # 创建客户端
            self._client = chromadb.Client(Settings(
                persist_directory=self.persist_directory,
                anonymized_telemetry=False
            ))
            
            # 获取或创建集合
            self._collection = self._client.get_or_create_collection(
                name=self.collection_name,
                metadata={"dimension": self.dimension, "metric": self.metric}
            )
            
            self._initialized = True
            logger.info(f"Chroma集合初始化成功: {self.collection_name}")
            return True
        
        except Exception as e:
            logger.error(f"Chroma初始化失败: {str(e)}")
            return False
    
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
        if not self._initialized:
            self.initialize()
        
        try:
            # 准备元数据
            metadatas = []
            if payloads:
                for payload in payloads:
                    # Chroma只支持简单的键值对
                    meta = {}
                    for key, value in payload.items():
                        if isinstance(value, (str, int, float, bool)):
                            meta[key] = value
                        else:
                            meta[key] = str(value)
                    metadatas.append(meta)
            else:
                metadatas = [None] * len(ids)
            
            # 添加到集合
            self._collection.add(
                ids=ids,
                embeddings=vectors,
                metadatas=metadatas
            )
            
            logger.info(f"成功添加 {len(ids)} 个向量到Chroma集合")
            return True
        
        except Exception as e:
            logger.error(f"添加向量失败: {str(e)}")
            return False
    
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
        if not self._initialized:
            self.initialize()
        
        try:
            # 准备查询参数
            where = None
            if filter_condition:
                where = filter_condition
            
            # 执行查询
            results = self._collection.query(
                query_embeddings=[query_vector],
                n_results=top_k,
                where=where
            )
            
            # 转换结果
            search_results = []
            if results and results["ids"]:
                for i in range(len(results["ids"][0])):
                    vector_id = results["ids"][0][i]
                    distance = results["distances"][0][i]
                    
                    # 转换距离为相似度
                    if self.metric == "cosine":
                        score = 1.0 - distance
                    elif self.metric == "l2":
                        score = 1.0 / (1.0 + distance)
                    else:
                        score = 1.0 / (1.0 + distance)
                    
                    # 获取元数据
                    metadata = None
                    if results.get("metadatas") and results["metadatas"][0]:
                        metadata = results["metadatas"][0][i]
                    
                    search_results.append(VectorSearchResult(
                        id=vector_id,
                        score=score,
                        payload=metadata or {},
                        distance=distance
                    ))
            
            return search_results
        
        except Exception as e:
            logger.error(f"搜索失败: {str(e)}")
            return []
    
    def delete(self, ids: List[str]) -> bool:
        """
        删除向量
        
        Args:
            ids: 要删除的ID列表
        
        Returns:
            是否删除成功
        """
        if not self._initialized:
            self.initialize()
        
        try:
            self._collection.delete(ids=ids)
            logger.info(f"成功删除 {len(ids)} 个向量")
            return True
        except Exception as e:
            logger.error(f"删除向量失败: {str(e)}")
            return False
    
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
        if not self._initialized:
            self.initialize()
        
        try:
            # Chroma的update实际上是通过delete+add实现的
            self._collection.delete(ids=ids)
            
            # 准备新数据
            embeddings = vectors if vectors else None
            
            # 准备元数据
            metadatas = []
            if payloads:
                for payload in payloads:
                    meta = {}
                    for key, value in payload.items():
                        if isinstance(value, (str, int, float, bool)):
                            meta[key] = value
                        else:
                            meta[key] = str(value)
                    metadatas.append(meta)
            
            # 添加更新后的数据
            self._collection.add(
                ids=ids,
                embeddings=embeddings,
                metadatas=metadatas if payloads else None
            )
            
            logger.info(f"成功更新 {len(ids)} 个向量")
            return True
        except Exception as e:
            logger.error(f"更新向量失败: {str(e)}")
            return False
    
    def get(self, ids: List[str]) -> List[VectorSearchResult]:
        """
        获取向量
        
        Args:
            ids: 向量ID列表
        
        Returns:
            向量列表
        """
        if not self._initialized:
            self.initialize()
        
        try:
            results = self._collection.get(ids=ids)
            
            search_results = []
            if results and results["ids"]:
                for i in range(len(results["ids"])):
                    metadata = None
                    if results.get("metadatas"):
                        metadata = results["metadatas"][i]
                    
                    search_results.append(VectorSearchResult(
                        id=results["ids"][i],
                        score=1.0,
                        payload=metadata or {}
                    ))
            
            return search_results
        
        except Exception as e:
            logger.error(f"获取向量失败: {str(e)}")
            return []
    
    def count(self) -> int:
        """
        获取向量数量
        
        Returns:
            向量数量
        """
        if not self._initialized:
            self.initialize()
        
        try:
            return self._collection.count()
        except Exception as e:
            logger.error(f"获取数量失败: {str(e)}")
            return 0
    
    def exists(self, ids: List[str]) -> List[bool]:
        """
        检查向量是否存在
        
        Args:
            ids: 向量ID列表
        
        Returns:
            存在状态列表
        """
        results = self.get(ids)
        existing_ids = {r.id for r in results}
        return [vector_id in existing_ids for vector_id in ids]
    
    def clear(self) -> bool:
        """
        清空所有向量
        
        Returns:
            是否清空成功
        """
        if not self._initialized:
            self.initialize()
        
        try:
            # 删除整个集合
            self._client.delete_collection(name=self.collection_name)
            
            # 重新创建
            self._collection = self._client.get_or_create_collection(
                name=self.collection_name,
                metadata={"dimension": self.dimension, "metric": self.metric}
            )
            
            logger.info("Chroma集合已清空")
            return True
        except Exception as e:
            logger.error(f"清空集合失败: {str(e)}")
            return False
    
    def save(self, path: str) -> bool:
        """
        保存集合（Chroma自动持久化）
        
        Args:
            path: 保存路径（会被忽略）
        
        Returns:
            是否保存成功
        """
        # Chroma默认自动持久化
        logger.info("Chroma数据已自动持久化到: " + self.persist_directory)
        return True
    
    def load(self, path: str) -> bool:
        """
        加载集合（Chroma自动加载）
        
        Args:
            path: 加载路径（会被忽略）
        
        Returns:
            是否加载成功
        """
        # Chroma默认从持久化目录加载
        return self.initialize()
    
    def get_collection_info(self) -> Dict[str, Any]:
        """
        获取集合信息
        
        Returns:
            集合信息
        """
        if not self._initialized:
            self.initialize()
        
        return {
            "name": self.collection_name,
            "dimension": self.dimension,
            "metric": self.metric,
            "total_vectors": self.count(),
            "persist_directory": self.persist_directory,
            "initialized": self._initialized
        }