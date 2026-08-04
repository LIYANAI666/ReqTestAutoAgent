"""
LangChain客户端封装
提供统一的LLM调用接口
"""
import os
from typing import Optional, List, Dict, Any, Callable
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from langchain_core.prompts import PromptTemplate
from .compat import LLMChain
from langchain_community.callbacks.manager import get_openai_callback

from utils.logger import get_logger
from config.settings import settings

logger = get_logger(__name__)


class LLMClient:
    """
    LangChain LLM客户端类
    
    封装LangChain的LLM调用，提供统一的接口
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        timeout: Optional[int] = None
    ):
        """
        初始化LLM客户端
        
        Args:
            api_key: OpenAI API密钥
            model: 模型名称
            temperature: 温度参数（创造性）
            max_tokens: 最大token数
            timeout: 超时时间（秒）
        """
        self.api_key = api_key or settings.LLM_API_KEY
        self.model = model or settings.LLM_MODEL
        self.temperature = temperature or settings.LLM_TEMPERATURE
        self.max_tokens = max_tokens or settings.LLM_MAX_TOKENS
        self.timeout = timeout or settings.LLM_TIMEOUT
        
        # 惰性初始化：仅在首次使用时创建ChatOpenAI实例
        self._llm = None
        logger.info(f"LLM客户端配置完成: model={self.model}, temperature={self.temperature}")
    
    @property
    def llm(self) -> ChatOpenAI:
        """获取LLM实例（惰性初始化）"""
        if self._llm is None:
            if not self.api_key:
                raise ValueError(
                    "未配置LLM API密钥。请设置环境变量OPENAI_API_KEY或在.env文件中配置LLM_API_KEY"
                )
            self._llm = ChatOpenAI(
                api_key=self.api_key,
                model=self.model,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                request_timeout=self.timeout
            )
            logger.info(f"LLM实例初始化完成: model={self.model}")
        return self._llm
    
    def chat(
        self,
        messages: List[Dict[str, str]],
        system_message: Optional[str] = None,
        **kwargs
    ) -> str:
        """
        聊天对话
        
        Args:
            messages: 消息列表，格式为 [{"role": "user", "content": "..."}]
            system_message: 系统消息
            **kwargs: 额外参数
        
        Returns:
            LLM响应文本
        """
        try:
            # 转换消息格式
            langchain_messages = []
            
            # 添加系统消息
            if system_message:
                langchain_messages.append(SystemMessage(content=system_message))
            
            # 转换用户消息
            for msg in messages:
                role = msg.get("role", "user")
                content = msg.get("content", "")
                
                if role == "user":
                    langchain_messages.append(HumanMessage(content=content))
                elif role == "assistant":
                    langchain_messages.append(AIMessage(content=content))
            
            # 调用LLM
            with get_openai_callback() as cb:
                response = self._llm(langchain_messages, **kwargs)
                
                logger.info(
                    f"LLM调用完成: tokens={cb.total_tokens}, "
                    f"cost=${cb.total_cost:.4f}"
                )
            
            return response.content
        
        except Exception as e:
            logger.error(f"LLM调用失败: {str(e)}", exc_info=True)
            raise
    
    def generate(
        self,
        prompt: str,
        system_message: Optional[str] = None,
        **kwargs
    ) -> str:
        """
        生成文本（简化接口）
        
        Args:
            prompt: 提示词
            system_message: 系统消息
            **kwargs: 额外参数
        
        Returns:
            LLM响应文本
        """
        messages = [{"role": "user", "content": prompt}]
        return self.chat(messages, system_message, **kwargs)
    
    def extract_json(
        self,
        prompt: str,
        system_message: Optional[str] = None,
        json_schema: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        提取JSON结构化数据
        
        Args:
            prompt: 提示词
            system_message: 系统消息
            json_schema: JSON Schema（可选）
        
        Returns:
            解析后的JSON数据
        """
        import json
        import re
        
        # 添加JSON提取提示
        if json_schema:
            schema_str = json.dumps(json_schema, ensure_ascii=False, indent=2)
            extraction_prompt = f"""{prompt}

请严格按照以下JSON Schema格式输出：
```json
{schema_str}
```

只输出JSON，不要添加任何解释或说明。"""
        else:
            extraction_prompt = f"""{prompt}

请以JSON格式输出结果。"""

        # 调用LLM
        response = self.generate(extraction_prompt, system_message)
        
        # 提取JSON
        json_match = re.search(r'\{[\s\S]*\}|\[[\s\S]*\]', response)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError as e:
                logger.warning(f"JSON解析失败: {str(e)}, 原始响应: {response}")
                raise ValueError(f"无法解析JSON: {str(e)}")
        else:
            raise ValueError("响应中未找到JSON数据")
    
    def create_chain(
        self,
        prompt_template: PromptTemplate,
        output_key: str = "text"
    ) -> LLMChain:
        """
        创建LLM Chain
        
        Args:
            prompt_template: Prompt模板
            output_key: 输出键名
        
        Returns:
            LLMChain实例
        """
        return LLMChain(
            llm=self._llm,
            prompt=prompt_template,
            output_key=output_key,
            verbose=settings.DEBUG
        )
    
    def run_chain(
        self,
        chain: LLMChain,
        input_data: Dict[str, Any],
        callbacks: Optional[List] = None
    ) -> Dict[str, Any]:
        """
        运行LLM Chain
        
        Args:
            chain: LLMChain实例
            input_data: 输入数据
            callbacks: 回调函数列表
        
        Returns:
            Chain执行结果
        """
        try:
            with get_openai_callback() as cb:
                result = chain.run(input_data, callbacks=callbacks)
                
                logger.info(
                    f"Chain执行完成: tokens={cb.total_tokens}, "
                    f"cost=${cb.total_cost:.4f}"
                )
            
            return result
        
        except Exception as e:
            logger.error(f"Chain执行失败: {str(e)}", exc_info=True)
            raise
    
    def get_token_count(self, text: str) -> int:
        """
        获取文本的token数量（估算）
        
        Args:
            text: 文本内容
        
        Returns:
            token数量
        """
        # 简单估算：中文约2字符=1token，英文约4字符=1token
        chinese_chars = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
        other_chars = len(text) - chinese_chars
        return int(chinese_chars / 2 + other_chars / 4)
    
    def estimate_cost(self, text: str) -> float:
        """
        估算API调用成本
        
        Args:
            text: 文本内容
        
        Returns:
            预估成本（美元）
        """
        tokens = self.get_token_count(text)
        
        # GPT-3.5-turbo价格：$0.002/1K tokens
        # GPT-4价格：$0.03/1K tokens (input)
        if "gpt-4" in self.model.lower():
            return tokens / 1000 * 0.03
        else:
            return tokens / 1000 * 0.002


class EmbeddingClient:
    """
    嵌入向量客户端类
    
    用于生成文本的向量表示
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "text-embedding-ada-002",
        dimensions: int = 1536
    ):
        """
        初始化嵌入客户端
        
        Args:
            api_key: OpenAI API密钥
            model: 嵌入模型名称
            dimensions: 向量维度
        """
        self.api_key = api_key or settings.LLM_API_KEY
        self.model = model
        self.dimensions = dimensions
        
        # 惰性初始化：仅在首次使用时创建嵌入模型实例
        self._embeddings = None
        logger.info(f"Embedding客户端配置完成: model={self.model}, dimensions={self.dimensions}")
    
    @property
    def embeddings(self) -> OpenAIEmbeddings:
        """获取嵌入模型实例（惰性初始化）"""
        if self._embeddings is None:
            if not self.api_key:
                raise ValueError(
                    "未配置LLM API密钥。请设置环境变量OPENAI_API_KEY或在.env文件中配置LLM_API_KEY"
                )
            self._embeddings = OpenAIEmbeddings(
                api_key=self.api_key,
                model=self.model
            )
            logger.info(f"Embedding实例初始化完成: model={self.model}")
        return self._embeddings
    
    def embed_text(self, text: str) -> List[float]:
        """
        获取文本的嵌入向量
        
        Args:
            text: 文本内容
        
        Returns:
            嵌入向量
        """
        try:
            vector = self._embeddings.embed_query(text)
            logger.debug(f"文本嵌入完成: length={len(vector)}")
            return vector
        
        except Exception as e:
            logger.error(f"文本嵌入失败: {str(e)}", exc_info=True)
            raise
    
    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """
        批量获取文本的嵌入向量
        
        Args:
            texts: 文本列表
        
        Returns:
            嵌入向量列表
        """
        try:
            vectors = self._embeddings.embed_documents(texts)
            logger.info(f"批量文本嵌入完成: count={len(texts)}")
            return vectors
        
        except Exception as e:
            logger.error(f"批量文本嵌入失败: {str(e)}", exc_info=True)
            raise
    
    def get_dimension(self) -> int:
        """获取向量维度"""
        return self.dimensions


# 全局客户端实例
_llm_client: Optional[LLMClient] = None
_embedding_client: Optional[EmbeddingClient] = None


def get_llm_client() -> LLMClient:
    """
    获取全局LLM客户端实例
    
    Returns:
        LLMClient实例
    """
    global _llm_client
    if _llm_client is None:
        _llm_client = LLMClient()
    return _llm_client


def get_embedding_client() -> EmbeddingClient:
    """
    获取全局嵌入客户端实例
    
    Returns:
        EmbeddingClient实例
    """
    global _embedding_client
    if _embedding_client is None:
        _embedding_client = EmbeddingClient()
    return _embedding_client


def reset_clients() -> None:
    """重置全局客户端（用于配置变更后）"""
    global _llm_client, _embedding_client
    _llm_client = None
    _embedding_client = None
    logger.info("全局客户端已重置")