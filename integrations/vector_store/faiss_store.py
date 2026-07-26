"""
FAISS向量存储实现
高性能向量相似度检索
"""
from typing import Any, Dict, List, Optional
import os
import json
import pickle
from datetime import datetime

import faiss
import numpy as np

from .base import BaseVectorStore, VectorSearchResult
from utils.logger import get_logger

logger = get_logger(__name__)


class FAISSVectorStore(BaseVectorStore):
    """
    FAISS向量存储
    
    使用FAISS实现高效的向量相似度检索
    支持多种索引类型：Flat、IVF、HNSW等
    """
    
    def __init__(
        self,
        dimension: int = 1536,
        metric: str = "cosine",
        index_type: str = "flat",
        nlist: int = 100,
        nprobe: int = 10,
        **kwargs
    ):
        """
        初始化FAISS向量存储
        
        Args:
            dimension: 向量维度
            metric: 距离度量（cosine/l2/ip）
            index_type: 索引类型
                - flat: 暴力检索，最准确
                - ivf: 倒排文件索引，适合大数据集
                - hnsw: 图索引，高检索性能
            nlist: IVF索引的聚类数量
            nprobe: IVF检索的探查数量
            **kwargs: 额外参数
        """
        super().__init__(dimension, metric)
        self.index_type = index_type
        self.nlist = nlist
        self.nprobe = nprobe
        self._index: Optional[faiss.Index] = None
        self._id_to_index: Dict[str, int] = {}
        self._index_to_id: Dict[int, str] = {}
        self._payloads: Dict[str, Dict[str, Any]] = {}
        self._next_index = 0
        self._initialized = False
    
    def initialize(self) -> bool:
        """
        初始化FAISS索引
        
        Returns:
            是否初始化成功
        """
        try:
            # 创建索引
            if self.metric == "cosine":
                # 余弦相似度：先归一化，使用内积
                self._index = self._create_index(distance_metric="ip")
            elif self.metric == "l2":
                # L2距离
                self._index = self._create_index(distance_metric="l2")
            else:
                # 内积
                self._index = self._create_index(distance_metric="ip")
            
            self._initialized = True
            logger.info(f"FAISS索引初始化成功: {self.index_type}, dimension={self.dimension}")
            return True
        
        except Exception as e:
            logger.error(f"FAISS索引初始化失败: {str(e)}")
            return False
    
    def _create_index(self, distance_metric: str) -> faiss.Index:
        """
        创建FAISS索引
        
        Args:
            distance_metric: 距离度量
        
        Returns:
            FAISS索引
        """
        dimension = self.dimension
        
        if self.index_type == "flat":
            # Flat索引：暴力检索
            if distance_metric == "l2":
                index = faiss.IndexFlatL2(dimension)
            else:
                index = faiss.IndexFlatIP(dimension)
        
        elif self.index_type == "ivf":
            # IVF索引：倒排文件
            if distance_metric == "l2":
                quantizer = faiss.IndexFlatL2(dimension)
            else:
                quantizer = faiss.IndexFlatIP(dimension)
            
            index = faiss.IndexIVFFlat(quantizer, dimension, self.nlist)
            
            # 设置探查数量
            if hasattr(index, "nprobe"):
                index.nprobe = self.nprobe
        
        elif self.index_type == "hnsw":
            # HNSW索引：图索引
            index = faiss.IndexHNSWFlat(dimension, 16)
        
        elif self.index_type == "pq":
            # PQ索引：乘积量化，适合超大数据集
            m = 16  # 子向量维度
            bits = 8  # 每子向量位数
            index = faiss.IndexPQ(dimension, m, bits)
        
        else:
            raise ValueError(f"不支持的索引类型: {self.index_type}")
        
        return index
    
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
            # 转换为numpy数组
            vectors_array = np.array(vectors, dtype=np.float32)
            
            # 归一化（如果使用余弦相似度）
            if self.metric == "cosine":
                norms = np.linalg.norm(vectors_array, axis=1, keepdims=True)
                norms = np.where(norms == 0, 1, norms)
                vectors_array = vectors_array / norms
            
            # 添加到索引
            self._index.add(vectors_array)
            
            # 记录ID映射
            for i, vector_id in enumerate(ids):
                self._id_to_index[vector_id] = self._next_index + i
                self._index_to_id[self._next_index + i] = vector_id
            
            # 记录payload
            if payloads:
                for i, vector_id in enumerate(ids):
                    self._payloads[vector_id] = payloads[i]
            
            self._next_index += len(ids)
            
            logger.info(f"成功添加 {len(ids)} 个向量到FAISS索引")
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
            filter_condition: 过滤条件（暂不支持）
        
        Returns:
            搜索结果列表
        """
        if not self._initialized:
            self.initialize()
        
        try:
            # 转换为numpy数组
            query_array = np.array([query_vector], dtype=np.float32)
            
            # 归一化（如果使用余弦相似度）
            if self.metric == "cosine":
                norm = np.linalg.norm(query_array)
                if norm > 0:
                    query_array = query_array / norm
            
            # 搜索
            k = min(top_k, self._index.ntotal)
            if k == 0:
                return []
            
            distances, indices = self._index.search(query_array, k)
            
            # 转换为结果
            results = []
            for i, idx in enumerate(indices[0]):
                if idx < 0:
                    continue
                
                vector_id = self._index_to_id.get(int(idx))
                if not vector_id:
                    continue
                
                # 计算相似度
                distance = float(distances[0][i])
                
                # 转换距离为相似度
                if self.metric == "cosine":
                    # 内积就是余弦相似度（已归一化）
                    score = float(distance)
                elif self.metric == "l2":
                    # L2距离转换为相似度
                    score = 1.0 / (1.0 + distance)
                else:
                    # 内积，转换为相似度
                    score = (distance + 1) / 2
                
                # 应用过滤条件
                payload = self._payloads.get(vector_id, {})
                if filter_condition and not self._match_filter(payload, filter_condition):
                    continue
                
                results.append(VectorSearchResult(
                    id=vector_id,
                    score=score,
                    payload=payload,
                    distance=distance
                ))
            
            return results
        
        except Exception as e:
            logger.error(f"搜索失败: {str(e)}")
            return []
    
    def _match_filter(
        self,
        payload: Dict[str, Any],
        filter_condition: Dict[str, Any]
    ) -> bool:
        """
        匹配过滤条件
        
        Args:
            payload: 数据负载
            filter_condition: 过滤条件
        
        Returns:
            是否匹配
        """
        for key, value in filter_condition.items():
            if payload.get(key) != value:
                return False
        return True
    
    def delete(self, ids: List[str]) -> bool:
        """
        删除向量（FAISS不支持单个删除，需要重建索引）
        
        Args:
            ids: 要删除的ID列表
        
        Returns:
            是否删除成功
        """
        # FAISS不支持高效删除，这里标记为不支持
        logger.warning("FAISS不支持单个向量删除，建议重建索引")
        return False
    
    def update(
        self,
        ids: List[str],
        vectors: Optional[List[List[float]]] = None,
        payloads: Optional[List[Dict[str, Any]]] = None
    ) -> bool:
        """
        更新向量（FAISS不支持单个更新，需要重建索引）
        
        Args:
            ids: 向量ID列表
            vectors: 新向量列表
            payloads: 新附加数据列表
        
        Returns:
            是否更新成功
        """
        # FAISS不支持高效更新，这里标记为不支持
        logger.warning("FAISS不支持单个向量更新，建议重建索引")
        return False
    
    def get(self, ids: List[str]) -> List[VectorSearchResult]:
        """
        获取向量
        
        Args:
            ids: 向量ID列表
        
        Returns:
            向量列表
        """
        results = []
        for vector_id in ids:
            if vector_id in self._payloads:
                results.append(VectorSearchResult(
                    id=vector_id,
                    score=1.0,
                    payload=self._payloads[vector_id]
                ))
        return results
    
    def count(self) -> int:
        """
        获取向量数量
        
        Returns:
            向量数量
        """
        if self._index:
            return self._index.ntotal
        return 0
    
    def exists(self, ids: List[str]) -> List[bool]:
        """
        检查向量是否存在
        
        Args:
            ids: 向量ID列表
        
        Returns:
            存在状态列表
        """
        return [vector_id in self._id_to_index for vector_id in ids]
    
    def clear(self) -> bool:
        """
        清空所有向量
        
        Returns:
            是否清空成功
        """
        try:
            self._index = self._create_index(
                "l2" if self.metric == "l2" else "ip"
            )
            self._id_to_index.clear()
            self._index_to_id.clear()
            self._payloads.clear()
            self._next_index = 0
            logger.info("FAISS索引已清空")
            return True
        except Exception as e:
            logger.error(f"清空索引失败: {str(e)}")
            return False
    
    def save(self, path: str) -> bool:
        """
        保存索引到文件
        
        Args:
            path: 保存路径
        
        Returns:
            是否保存成功
        """
        try:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            
            # 保存FAISS索引
            faiss.write_index(self._index, f"{path}.index")
            
            # 保存ID映射和payloads
            metadata = {
                "id_to_index": self._id_to_index,
                "index_to_id": {str(k): v for k, v in self._index_to_id.items()},
                "payloads": self._payloads,
                "next_index": self._next_index,
                "dimension": self.dimension,
                "metric": self.metric,
                "index_type": self.index_type
            }
            
            with open(f"{path}.meta", "wb") as f:
                pickle.dump(metadata, f)
            
            logger.info(f"FAISS索引已保存到: {path}")
            return True
        
        except Exception as e:
            logger.error(f"保存索引失败: {str(e)}")
            return False
    
    def load(self, path: str) -> bool:
        """
        从文件加载索引
        
        Args:
            path: 加载路径
        
        Returns:
            是否加载成功
        """
        try:
            # 加载FAISS索引
            self._index = faiss.read_index(f"{path}.index")
            
            # 加载元数据
            with open(f"{path}.meta", "rb") as f:
                metadata = pickle.load(f)
            
            self._id_to_index = metadata["id_to_index"]
            self._index_to_id = {int(k): v for k, v in metadata["index_to_id"].items()}
            self._payloads = metadata["payloads"]
            self._next_index = metadata["next_index"]
            self._initialized = True
            
            logger.info(f"FAISS索引已从 {path} 加载")
            return True
        
        except Exception as e:
            logger.error(f"加载索引失败: {str(e)}")
            return False
    
    def get_index_info(self) -> Dict[str, Any]:
        """
        获取索引信息
        
        Returns:
            索引信息
        """
        return {
            "dimension": self.dimension,
            "metric": self.metric,
            "index_type": self.index_type,
            "total_vectors": self.count(),
            "initialized": self._initialized
        }