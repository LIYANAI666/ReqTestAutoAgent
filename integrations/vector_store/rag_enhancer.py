"""
RAG增强模块
提供HyDE（假设文档嵌入）和重排序等高级检索策略
"""
from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field, ConfigDict

from utils.logger import get_logger

logger = get_logger(__name__)


class RAGResult(BaseModel):
    """RAG检索结果"""
    content: str
    score: float = 0.0
    metadata: Dict[str, Any] = Field(default_factory=dict)
    source: str = ""

    model_config = ConfigDict(extra="allow")


class HyDERetriever:
    """
    HyDE（Hypothetical Document Embeddings）检索器
    
    原理：
    1. 使用LLM生成假设性文档（即使没有找到实际文档）
    2. 将假设文档嵌入后用于检索
    3. 提高检索的语义准确性
    
    适用场景：零样本检索、跨领域检索
    """
    
    def __init__(self, llm_client=None, embedding_client=None):
        """
        初始化HyDE检索器
        
        Args:
            llm_client: LLM客户端（用于生成假设文档）
            embedding_client: 嵌入客户端（用于向量化）
        """
        self._llm = llm_client
        self._embedding = embedding_client
    
    def generate_hypothetical_doc(
        self,
        query: str,
        context: str = "",
        doc_type: str = "测试用例"
    ) -> str:
        """
        生成假设文档
        
        Args:
            query: 查询文本
            context: 附加上下文
            doc_type: 文档类型描述
        
        Returns:
            假设文档内容
        """
        if not self._llm:
            logger.warning("LLM客户端未配置，跳过HyDE，使用原查询")
            return query
        
        prompt = f"""Generate a hypothetical {doc_type} document that would answer the following query.
Write the document in Chinese, be specific and detailed.

Query: {query}
{f'Context: {context}' if context else ''}

Hypothetical document:"""
        
        try:
            response = self._llm.generate(prompt)
            logger.debug(f"HyDE generated {len(response)} chars")
            return response
        except Exception as e:
            logger.warning(f"HyDE生成失败: {e}，使用原查询")
            return query
    
    def retrieve(
        self,
        query: str,
        vector_store: Any,
        top_k: int = 5,
        context: str = "",
        doc_type: str = "测试用例",
        use_hyde: bool = True
    ) -> List[RAGResult]:
        """
        执行HyDE检索
        
        Args:
            query: 查询文本
            vector_store: 向量存储实例
            top_k: 返回结果数
            context: 附加上下文
            doc_type: 文档类型
            use_hyde: 是否启用HyDE
        
        Returns:
            检索结果列表
        """
        # 生成假设文档
        search_text = query
        if use_hyde:
            search_text = self.generate_hypothetical_doc(query, context, doc_type)
        
        # 嵌入并检索
        try:
            results = vector_store.search(search_text, k=top_k * 2)  # 获取2倍结果用于重排序
        except Exception as e:
            logger.error(f"向量检索失败: {e}")
            return []
        
        # 转换为RAGResult
        rag_results = []
        for r in results:
            rag_results.append(RAGResult(
                content=r.get("content", ""),
                score=r.get("score", 0.0),
                metadata=r.get("metadata", {}),
                source=r.get("source", "vector_store")
            ))
        
        return rag_results


class Reranker:
    """
    重排序器
    
    使用多种策略对检索结果进行重排序：
    1. LLM打分：使用LLM评估文档与查询的相关性
    2. 关键词匹配：基于关键词重叠度加分
    3. 多样性惩罚：对相似文档降权
    """
    
    def __init__(self, llm_client=None):
        self._llm = llm_client
    
    def rerank(
        self,
        query: str,
        results: List[RAGResult],
        top_k: int = 5,
        strategy: str = "hybrid"
    ) -> List[RAGResult]:
        """
        重排序检索结果
        
        Args:
            query: 查询文本
            results: 原始检索结果
            top_k: 返回结果数
            strategy: 重排序策略 (keyword/llm/hybrid)
        
        Returns:
            重排序后的结果
        """
        if not results:
            return []
        
        if strategy == "keyword":
            return self._keyword_rerank(query, results, top_k)
        elif strategy == "llm" and self._llm:
            return self._llm_rerank(query, results, top_k)
        else:
            return self._hybrid_rerank(query, results, top_k)
    
    def _keyword_rerank(
        self,
        query: str,
        results: List[RAGResult],
        top_k: int
    ) -> List[RAGResult]:
        """基于关键词匹配的重排序"""
        query_words = set(query.lower().split())
        
        for r in results:
            content_words = set(r.content.lower().split())
            overlap = len(query_words & content_words)
            # 关键词加分
            r.score = r.score * 0.7 + (overlap / max(len(query_words), 1)) * 0.3
        
        results.sort(key=lambda x: x.score, reverse=True)
        return results[:top_k]
    
    def _llm_rerank(
        self,
        query: str,
        results: List[RAGResult],
        top_k: int
    ) -> List[RAGResult]:
        """使用LLM进行重排序"""
        if not self._llm:
            return self._keyword_rerank(query, results, top_k)
        
        # 构建评分prompt
        docs_text = "\n\n".join([
            f"[{i}] {r.content[:200]}"
            for i, r in enumerate(results)
        ])
        
        prompt = f"""Rate the relevance of each document to the query on a scale of 0-10.
Return ONLY a JSON array of scores.

Query: {query}

Documents:
{docs_text}

Scores (JSON array):"""
        
        try:
            import json
            response = self._llm.generate(prompt)
            # 提取JSON
            import re
            json_match = re.search(r'\[[\d,\s]+\]', response)
            if json_match:
                scores = json.loads(json_match.group())
                for i, r in enumerate(results[:len(scores)]):
                    if i < len(scores):
                        r.score = scores[i] / 10.0  # 归一化到0-1
        except Exception as e:
            logger.warning(f"LLM重排序失败: {e}")
        
        results.sort(key=lambda x: x.score, reverse=True)
        return results[:top_k]
    
    def _hybrid_rerank(
        self,
        query: str,
        results: List[RAGResult],
        top_k: int
    ) -> List[RAGResult]:
        """混合重排序：关键词 + 多样性"""
        # 先关键词重排
        results = self._keyword_rerank(query, results, len(results))
        
        # 多样性惩罚 (MMR算法简化版)
        final = []
        for r in results:
            if not final:
                final.append(r)
                continue
            
            # 计算与已选结果的最大相似度
            max_sim = 0.0
            for selected in final:
                sim = self._text_similarity(r.content, selected.content)
                max_sim = max(max_sim, sim)
            
            # MMR: 相关度 - 多样性惩罚
            r.score = r.score * 0.7 - max_sim * 0.3
            final.append(r)
        
        final.sort(key=lambda x: x.score, reverse=True)
        return final[:top_k]
    
    def _text_similarity(self, a: str, b: str) -> float:
        """简单的文本相似度（Jaccard）"""
        if not a or not b:
            return 0.0
        set_a = set(a.lower().split())
        set_b = set(b.lower().split())
        if not set_a or not set_b:
            return 0.0
        return len(set_a & set_b) / len(set_a | set_b)


class RAGEnhancer:
    """
    RAG增强器
    
    组合HyDE检索和重排序，提供端到端的增强检索能力
    """
    
    def __init__(self, llm_client=None, embedding_client=None):
        self.hyde = HyDERetriever(llm_client, embedding_client)
        self.reranker = Reranker(llm_client)
    
    def enhanced_search(
        self,
        query: str,
        vector_store: Any,
        top_k: int = 5,
        context: str = "",
        use_hyde: bool = True,
        rerank_strategy: str = "hybrid"
    ) -> List[RAGResult]:
        """
        增强检索：HyDE + 重排序
        
        Args:
            query: 查询文本
            vector_store: 向量存储
            top_k: 返回结果数
            context: 上下文
            use_hyde: 是否启用HyDE
            rerank_strategy: 重排序策略
        
        Returns:
            优化后的检索结果
        """
        # HyDE检索
        results = self.hyde.retrieve(
            query=query,
            vector_store=vector_store,
            top_k=top_k * 2,
            context=context,
            use_hyde=use_hyde
        )
        
        if not results:
            return []
        
        # 重排序
        results = self.reranker.rerank(
            query=query,
            results=results,
            top_k=top_k,
            strategy=rerank_strategy
        )
        
        return results