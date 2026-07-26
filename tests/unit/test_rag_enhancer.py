"""
RAG增强器单元测试 - 第3轮优化
"""
import pytest
from unittest.mock import MagicMock, patch

from integrations.vector_store.rag_enhancer import (
    HyDERetriever,
    Reranker,
    RAGEnhancer,
    RAGResult,
)


class TestHyDERetriever:
    """HyDE检索器测试"""

    def test_init_without_llm(self):
        """测试无LLM初始化"""
        retriever = HyDERetriever()
        assert retriever._llm is None

    def test_init_with_llm(self):
        """测试带LLM初始化"""
        mock_llm = MagicMock()
        retriever = HyDERetriever(llm_client=mock_llm)
        assert retriever._llm is mock_llm

    def test_generate_hypothetical_doc_without_llm(self):
        """测试无LLM时返回原查询"""
        retriever = HyDERetriever()
        result = retriever.generate_hypothetical_doc("测试查询")
        assert result == "测试查询"

    def test_generate_hypothetical_doc_with_llm(self):
        """测试带LLM时生成假设文档"""
        mock_llm = MagicMock()
        mock_llm.generate.return_value = "假设的测试用例文档"
        retriever = HyDERetriever(llm_client=mock_llm)

        result = retriever.generate_hypothetical_doc("测试查询", "上下文")

        assert result == "假设的测试用例文档"
        mock_llm.generate.assert_called_once()

    def test_generate_hypothetical_doc_llm_error(self):
        """测试LLM生成失败时回退"""
        mock_llm = MagicMock()
        mock_llm.generate.side_effect = Exception("LLM错误")
        retriever = HyDERetriever(llm_client=mock_llm)

        result = retriever.generate_hypothetical_doc("测试查询")

        assert result == "测试查询"  # 回退到原查询

    def test_retrieve_without_hyde(self):
        """测试不使用HyDE的检索"""
        mock_vs = MagicMock()
        mock_vs.search.return_value = [
            {"content": "结果1", "score": 0.9, "metadata": {}, "source": "test"},
            {"content": "结果2", "score": 0.7, "metadata": {}, "source": "test"},
        ]

        retriever = HyDERetriever()
        results = retriever.retrieve("测试查询", mock_vs, use_hyde=False)

        assert len(results) == 2
        assert results[0].content == "结果1"
        assert results[0].score == 0.9

    def test_retrieve_vector_store_error(self):
        """测试向量存储检索失败"""
        mock_vs = MagicMock()
        mock_vs.search.side_effect = Exception("检索失败")

        retriever = HyDERetriever()
        results = retriever.retrieve("测试查询", mock_vs)

        assert results == []


class TestReranker:
    """重排序器测试"""

    def setup_method(self):
        self.reranker = Reranker()
        self.results = [
            RAGResult(content="登录功能测试用例", score=0.8),
            RAGResult(content="注册页面测试", score=0.6),
            RAGResult(content="用户权限管理", score=0.5),
            RAGResult(content="登录功能异常处理", score=0.9),
        ]

    def test_keyword_rerank(self):
        """测试关键词重排序"""
        results = self.reranker.rerank("登录功能测试", self.results, top_k=3, strategy="keyword")

        assert len(results) == 3
        # 与"登录功能测试"最相关的应该排前面
        assert "登录" in results[0].content

    def test_hybrid_rerank(self):
        """测试混合重排序"""
        results = self.reranker.rerank("登录功能", self.results, top_k=2, strategy="hybrid")

        assert len(results) == 2
        # 混合重排序应该考虑多样性
        assert results[0].content != results[1].content

    def test_rerank_empty_results(self):
        """测试空结果重排序"""
        results = self.reranker.rerank("测试", [], top_k=5)
        assert results == []

    def test_text_similarity(self):
        """测试文本相似度计算"""
        # 中文文本按空格分词后Jaccard相似度，无空格时视为一个token
        # 使用英文测试更准确
        sim = self.reranker._text_similarity("login functional test", "login abnormal case")
        assert sim >= 0.2  # 应该有一定相似度

        sim = self.reranker._text_similarity("login test", "user management")
        assert sim < 0.5  # 应该较低

    def test_text_similarity_empty(self):
        """测试空文本相似度"""
        assert self.reranker._text_similarity("", "") == 0.0
        assert self.reranker._text_similarity("test", "") == 0.0


class TestRAGEnhancer:
    """RAG增强器测试"""

    def test_init(self):
        """测试初始化"""
        mock_llm = MagicMock()
        enhancer = RAGEnhancer(llm_client=mock_llm)
        assert enhancer.hyde is not None
        assert enhancer.reranker is not None

    def test_enhanced_search(self):
        """测试增强检索"""
        mock_vs = MagicMock()
        mock_vs.search.return_value = [
            {"content": f"结果{i}", "score": 1.0 - i * 0.1, "metadata": {}, "source": "test"}
            for i in range(10)
        ]

        enhancer = RAGEnhancer()
        results = enhancer.enhanced_search(
            "测试查询", mock_vs, top_k=3, use_hyde=False
        )

        assert len(results) == 3
        assert all(isinstance(r, RAGResult) for r in results)


class TestRAGResult:
    """RAGResult模型测试"""

    def test_rag_result_fields(self):
        """测试RAGResult字段"""
        result = RAGResult(
            content="测试内容",
            score=0.85,
            metadata={"key": "value"},
            source="vector_store"
        )
        assert result.content == "测试内容"
        assert result.score == 0.85
        assert result.metadata == {"key": "value"}
        assert result.source == "vector_store"

    def test_rag_result_defaults(self):
        """测试RAGResult默认值"""
        result = RAGResult(content="测试")
        assert result.score == 0.0
        assert result.metadata == {}
        assert result.source == ""