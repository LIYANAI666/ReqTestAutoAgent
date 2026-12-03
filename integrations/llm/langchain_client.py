"""
LangChain客户端封装
提供统一的LLM调用接口
"""
import os
from contextvars import ContextVar
from typing import Optional, List, Dict, Any, Callable
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from langchain_core.prompts import PromptTemplate
from .compat import LLMChain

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
        timeout: Optional[int] = None,
        base_url: Optional[str] = None
    ):
        """
        初始化LLM客户端
        
        Args:
            api_key: OpenAI API密钥
            model: 模型名称
            temperature: 温度参数（创造性）
            max_tokens: 最大token数
            timeout: 超时时间（秒）
            base_url: OpenAI 兼容端点（如通义千问/DeepSeek）
        """
        self.api_key = api_key or settings.LLM_API_KEY
        self.model = model or settings.LLM_MODEL
        self.temperature = temperature or settings.LLM_TEMPERATURE
        self.max_tokens = max_tokens or settings.LLM_MAX_TOKENS
        self.timeout = timeout or settings.LLM_TIMEOUT
        self.base_url = base_url or settings.LLM_BASE_URL or None
        
        # 惰性初始化：仅在首次使用时创建ChatOpenAI实例
        self._llm = None
        self._vision_llm = None
        logger.info(
            f"LLM客户端配置完成: model={self.model}, base_url={self.base_url}, "
            f"temperature={self.temperature}"
        )
    
    def _build_chat_openai(self, model: str):
        """构建 ChatOpenAI 实例，统一处理 base_url 兼容"""
        kwargs = {
            "api_key": self.api_key,
            "model": model,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "request_timeout": self.timeout,
        }
        if self.base_url:
            kwargs["base_url"] = self.base_url
        return ChatOpenAI(**kwargs)
    
    @property
    def llm(self) -> ChatOpenAI:
        """获取LLM实例（惰性初始化）"""
        if self._llm is None:
            if not self.api_key:
                raise ValueError(
                    "未配置LLM API密钥。请设置环境变量OPENAI_API_KEY或在.env文件中配置LLM_API_KEY"
                )
            self._llm = self._build_chat_openai(self.model)
            logger.info(f"LLM实例初始化完成: model={self.model}")
        return self._llm
    
    def _get_vision_llm(self) -> ChatOpenAI:
        """获取视觉模型实例（惰性初始化）"""
        if self._vision_llm is None:
            if not self.api_key:
                raise ValueError("未配置LLM API密钥，无法进行图像分析")
            vision_model = settings.LLM_VISION_MODEL or self.model
            self._vision_llm = self._build_chat_openai(vision_model)
            logger.info(f"视觉模型初始化完成: model={vision_model}")
        return self._vision_llm
    
    def analyze_images(
        self,
        prompt: str,
        image_data_uris: List[str],
        system_message: Optional[str] = None
    ) -> str:
        """
        多模态图像分析（用于 UI 原型图测试点提取）
        
        Args:
            prompt: 分析指令
            image_data_uris: 图片 data URI 列表（data:image/...;base64,...）
            system_message: 可选的系统提示
        
        Returns:
            模型文本响应
        """
        from langchain_core.messages import HumanMessage, SystemMessage as SysMsg
        
        content: List[Dict[str, Any]] = [{"type": "text", "text": prompt}]
        for uri in image_data_uris:
            content.append({"type": "image_url", "image_url": {"url": uri}})
        
        llm = self._get_vision_llm()
        messages = []
        if system_message:
            messages.append(SysMsg(content=system_message))
        messages.append(HumanMessage(content=content))
        
        response = llm.invoke(messages)
        return response.content
    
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
            
            # 调用LLM（langchain-core 1.x 已移除模型实例的 __call__，必须走 invoke）
            response = self.llm.invoke(langchain_messages, **kwargs)

            # 部分 OpenAI 兼容端点会返回 content 块列表，统一拼成纯文本
            if isinstance(getattr(response, "content", None), list):
                response.content = "".join(
                    block.get("text", "") if isinstance(block, dict) else str(block)
                    for block in response.content
                )

            # 从 response_metadata 读取 token 用量（langchain-core 原生支持，无需 langchain-community）
            usage = getattr(response, "usage_metadata", None) or {}
            total_tokens = usage.get("total_tokens", 0) if isinstance(usage, dict) else 0
            logger.info(f"LLM调用完成: tokens={total_tokens}")

            return response.content
        
        except Exception as e:
            logger.opt(exception=True).error(f"LLM调用失败: {str(e)}")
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
            llm=self.llm,  # 走惰性属性，直接取 _llm 会拿到 None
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
            result = chain.run(input_data, callbacks=callbacks)

            logger.info("Chain执行完成")

            return result
        
        except Exception as e:
            logger.opt(exception=True).error(f"Chain执行失败: {str(e)}")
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
            logger.opt(exception=True).error(f"文本嵌入失败: {str(e)}")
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
            logger.opt(exception=True).error(f"批量文本嵌入失败: {str(e)}")
            raise
    
    def get_dimension(self) -> int:
        """获取向量维度"""
        return self.dimensions


# 全局客户端实例
_llm_client: Optional[LLMClient] = None
_user_llm_clients: dict = {}
_embedding_client: Optional[EmbeddingClient] = None

# 当前请求/任务的用户上下文：未显式传 user_id 时，get_llm_client 会读取此值
_llm_user_context: ContextVar[Optional[str]] = ContextVar("llm_user_context", default=None)


def set_llm_user_context(user_id: Optional[str]):
    """绑定当前执行上下文的用户，返回用于恢复的 token。"""
    return _llm_user_context.set(user_id)


def reset_llm_user_context(token) -> None:
    """恢复绑定前的用户上下文。"""
    try:
        _llm_user_context.reset(token)
    except (ValueError, RuntimeError):
        _llm_user_context.set(None)


def get_llm_user_context() -> Optional[str]:
    return _llm_user_context.get()


def _task_model(task: Optional[str]) -> Optional[str]:
    """解析任务级模型覆盖；未配置返回 None"""
    if not task:
        return None
    return settings.task_model_overrides().get(task)


def get_llm_client(user_id: Optional[str] = None, task: Optional[str] = None) -> LLMClient:
    """
    获取LLM客户端实例

    Args:
        user_id: 传入时优先使用该用户在「AI 模型管理」中设为默认的配置；
                 未传入时读取当前请求上下文绑定的用户；
                 均未配置、未启用或密钥不可用时回退到 .env 全局配置
        task: 任务类型（analysis / generation 等），命中 LLM_TASK_MODELS 时
              使用映射模型，base_url 与 api_key 仍复用默认配置

    Returns:
        LLMClient实例
    """
    global _llm_client
    resolved_user_id = user_id or _llm_user_context.get()
    cache_key = (resolved_user_id, task or "default")

    resolved = None
    if resolved_user_id:
        try:
            from services.llm_config_resolver import resolve_user_llm_settings

            resolved = resolve_user_llm_settings(resolved_user_id)
        except Exception as exc:  # 配置解析失败不应阻断既有 .env 回退路径
            logger.warning(f"用户模型配置解析失败，回退全局配置: {exc}")
            resolved = None

    # 优先级：用户任务模型 > 全局 LLM_TASK_MODELS > 用户默认模型
    user_task_model = None
    if resolved and task:
        user_task_model = (getattr(resolved, "task_models", None) or {}).get(task)
    task_model = user_task_model or _task_model(task)

    if resolved:
        signature = f"{resolved.signature}|{task_model or ''}"
        cached = _user_llm_clients.get(cache_key)
        if cached and cached[0] == signature:
            return cached[1]
        client = LLMClient(
            api_key=resolved.api_key,
            model=task_model or resolved.model,
            base_url=resolved.base_url,
        )
        _user_llm_clients[cache_key] = (signature, client)
        logger.info(
            f"使用用户模型配置: user={resolved_user_id}, config={resolved.config_id}, "
            f"task={task or 'default'}, model={task_model or resolved.model}, "
            f"base_url={resolved.base_url}"
        )
        return client

    if task_model:
        cached = _user_llm_clients.get(cache_key)
        if cached and cached[0] == task_model:
            return cached[1]
        client = LLMClient(model=task_model)
        _user_llm_clients[cache_key] = (task_model, client)
        logger.info(f"使用任务模型配置: task={task}, model={task_model}")
        return client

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
    _user_llm_clients.clear()
    logger.info("全局客户端已重置")