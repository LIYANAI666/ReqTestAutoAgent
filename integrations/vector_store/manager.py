"""
向量存储管理器
统一管理多个向量存储集合
"""
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime

from .base import BaseVectorStore, VectorStoreFactory, VectorSearchResult
from integrations.llm import get_embedding_client
from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class CollectionConfig:
    """
    集合配置
    
    定义向量存储集合的配置信息
    """
    name: str                          # 集合名称
    dimension: int = 1536              # 向量维度
    metric: str = "cosine"             # 距离度量
    description: str = ""             # 描述
    store_type: str = "faiss"         # 存储类型
    index_type: str = "flat"           # 索引类型（仅FAISS）
    metadata: Dict[str, Any] = field(default_factory=dict)  # 额外元数据


class VectorStoreManager:
    """
    向量存储管理器
    
    统一管理多个向量存储集合
    """
    
    def __init__(self, store_type: str = "faiss"):
        """
        初始化向量存储管理器
        
        Args:
            store_type: 默认存储类型（faiss/chroma）
        """
        self.store_type = store_type
        self._stores: Dict[str, BaseVectorStore] = {}
        self._configs: Dict[str, CollectionConfig] = {}
        self._embedding_client = get_embedding_client()
    
    def create_collection(
        self,
        name: str,
        dimension: Optional[int] = None,
        metric: str = "cosine",
        description: str = "",
        store_type: Optional[str] = None,
        index_type: str = "flat"
    ) -> bool:
        """
        创建集合
        
        Args:
            name: 集合名称
            dimension: 向量维度（默认使用embedding模型的维度）
            metric: 距离度量
            description: 描述
            store_type: 存储类型（默认使用管理器的默认类型）
            index_type: 索引类型
        
        Returns:
            是否创建成功
        """
        try:
            # 如果已存在，直接返回
            if name in self._stores:
                logger.warning(f"集合 {name} 已存在")
                return True
            
            # 确定维度
            if dimension is None:
                dimension = 1536  # 默认GPT的embedding维度
            
            # 确定存储类型
            store_type = store_type or self.store_type
            
            # 创建配置
            config = CollectionConfig(
                name=name,
                dimension=dimension,
                metric=metric,
                description=description,
                store_type=store_type,
                index_type=index_type
            )
            self._configs[name] = config
            
            # 创建存储实例
            if store_type == "faiss":
                from .faiss_store import FAISSVectorStore
                store = FAISSVectorStore(
                    dimension=dimension,
                    metric=metric,
                    index_type=index_type
                )
            elif store_type == "chroma":
                from .chroma_store import ChromaVectorStore
                store = ChromaVectorStore(
                    dimension=dimension,
                    metric=metric
                )
            else:
                raise ValueError(f"不支持的存储类型: {store_type}")
            
            # 初始化存储
            if not store.initialize():
                raise RuntimeError(f"初始化存储失败: {name}")
            
            self._stores[name] = store
            logger.info(f"成功创建集合: {name}, 类型: {store_type}")
            return True
        
        except Exception as e:
            logger.error(f"创建集合失败: {str(e)}")
            return False
    
    def add_vectors(
        self,
        collection: str,
        documents: List[Dict[str, Any]]
    ) -> bool:
        """
        添加向量到集合
        
        Args:
            collection: 集合名称
            documents: 文档列表，每个文档包含id、content等字段
        
        Returns:
            是否添加成功
        """
        if collection not in self._stores:
            logger.error(f"集合不存在: {collection}")
            return False
        
        try:
            store = self._stores[collection]
            
            # 提取文本和元数据
            texts = []
            ids = []
            payloads = []
            
            for doc in documents:
                doc_id = doc.get("id")
                content = doc.get("content", "")
                
                if not doc_id or not content:
                    continue
                
                ids.append(doc_id)
                texts.append(content)
                payloads.append({
                    "content": content[:200],  # 保存内容摘要
                    **{k: v for k, v in doc.items() 
                       if k not in ["id", "content", "embedding"]}
                })
            
            # 生成向量
            embeddings = self._embedding_client.embed_texts(texts)
            
            # 添加到存储
            return store.add(ids, embeddings, payloads)
        
        except Exception as e:
            logger.error(f"添加向量失败: {str(e)}")
            return False
    
    def search(
        self,
        collection: str,
        query: str,
        top_k: int = 5,
        filter_condition: Optional[Dict[str, Any]] = None
    ) -> List[VectorSearchResult]:
        """
        搜索相似文档
        
        Args:
            collection: 集合名称
            query: 查询文本
            top_k: 返回数量
            filter_condition: 过滤条件
        
        Returns:
            搜索结果列表
        """
        if collection not in self._stores:
            logger.error(f"集合不存在: {collection}")
            return []
        
        try:
            store = self._stores[collection]
            
            # 生成查询向量
            query_vector = self._embedding_client.embed_text(query)
            
            # 搜索
            return store.search(query_vector, top_k, filter_condition)
        
        except Exception as e:
            logger.error(f"搜索失败: {str(e)}")
            return []
    
    def delete_collection(self, name: str) -> bool:
        """
        删除集合
        
        Args:
            name: 集合名称
        
        Returns:
            是否删除成功
        """
        if name not in self._stores:
            return True
        
        try:
            store = self._stores[name]
            store.clear()
            del self._stores[name]
            if name in self._configs:
                del self._configs[name]
            
            logger.info(f"删除集合: {name}")
            return True
        except Exception as e:
            logger.error(f"删除集合失败: {str(e)}")
            return False
    
    def save_all(self, path: str) -> bool:
        """
        保存所有集合
        
        Args:
            path: 保存路径
        
        Returns:
            是否保存成功
        """
        success = True
        for name, store in self._stores.items():
            store_path = f"{path}/{name}"
            if not store.save(store_path):
                success = False
                logger.error(f"保存集合失败: {name}")
        
        return success
    
    def load_all(self, path: str) -> bool:
        """
        加载所有集合
        
        Args:
            path: 加载路径
        
        Returns:
            是否加载成功
        """
        try:
            for name in self._configs.keys():
                store_path = f"{path}/{name}"
                if name in self._stores:
                    if not self._stores[name].load(store_path):
                        logger.warning(f"加载集合失败: {name}")
        except Exception as e:
            logger.error(f"加载集合失败: {str(e)}")
            return False
        
        return True
    
    def list_collections(self) -> List[str]:
        """列出所有集合"""
        return list(self._stores.keys())
    
    def get_collection_info(self, name: str) -> Optional[Dict[str, Any]]:
        """
        获取集合信息
        
        Args:
            name: 集合名称
        
        Returns:
            集合信息
        """
        if name not in self._stores:
            return None
        
        store = self._stores[name]
        
        if isinstance(store, FAISSVectorStore):
            return store.get_index_info()
        elif hasattr(store, 'get_collection_info'):
            return store.get_collection_info()
        
        return {
            "name": name,
            "total_vectors": store.count(),
            "initialized": store.is_initialized()
        }
    
    def get_collection(self, name: str) -> Optional[BaseVectorStore]:
        """
        获取集合
        
        Args:
            name: 集合名称
        
        Returns:
            向量存储实例
        """
        return self._stores.get(name)


# FAISSVectorStore的导入问题处理
try:
    from .faiss_store import FAISSVectorStore
except ImportError:
    FAISSVectorStore = None


# 全局向量存储管理器实例
_vector_store_manager: Optional[VectorStoreManager] = None


def get_vector_store_manager() -> VectorStoreManager:
    """
    获取全局向量存储管理器实例
    
    Returns:
        VectorStoreManager实例
    """
    global _vector_store_manager
    if _vector_store_manager is None:
        _vector_store_manager = VectorStoreManager()
    return _vector_store_manager


def init_default_collections() -> bool:
    """
    初始化默认集合
    
    创建项目所需的默认向量存储集合
    
    Returns:
        是否初始化成功
    """
    manager = get_vector_store_manager()
    
    # 创建需求集合
    manager.create_collection(
        name="requirements",
        dimension=1536,
        metric="cosine",
        description="需求文档向量存储"
    )
    
    # 创建测试用例集合
    manager.create_collection(
        name="testcases",
        dimension=1536,
        metric="cosine",
        description="测试用例向量存储"
    )
    
    # 创建BUG集合
    manager.create_collection(
        name="bugs",
        dimension=1536,
        metric="cosine",
        description="BUG记录向量存储"
    )
    
    logger.info("默认向量存储集合初始化完成")
    return True