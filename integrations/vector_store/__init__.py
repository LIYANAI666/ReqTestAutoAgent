"""
向量存储模块
提供向量数据库的存储和检索功能
"""

from .base import (
    BaseVectorStore,
    VectorSearchResult,
    VectorMetadata,
    VectorStoreFactory
)

from .faiss_store import FAISSVectorStore

# 尝试导入 ChromaVectorStore，如果失败则跳过（可能是因为 sqlite3 版本问题）
try:
    from .chroma_store import ChromaVectorStore
except ImportError:
    ChromaVectorStore = None

from .manager import (
    VectorStoreManager,
    CollectionConfig,
    get_vector_store_manager,
    init_default_collections
)

__all__ = [
    # 基类
    "BaseVectorStore",
    "VectorSearchResult",
    "VectorMetadata",
    "VectorStoreFactory",
    
    # 实现
    "FAISSVectorStore",
    "ChromaVectorStore",
    
    # 管理器
    "VectorStoreManager",
    "CollectionConfig",
    "get_vector_store_manager",
    "init_default_collections"
]