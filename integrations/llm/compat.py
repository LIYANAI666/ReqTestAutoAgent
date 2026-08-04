"""
LangChain 1.x 兼容层
提供旧版 LLMChain 等 API 的兼容实现
"""
from typing import Any, Dict, Optional
from langchain_core.runnables import RunnableLambda, RunnablePassthrough
from langchain_core.language_models import BaseChatModel
from langchain_core.prompts import BasePromptTemplate

from utils.logger import get_logger

logger = get_logger(__name__)


class LLMChain:
    """
    LLMChain 兼容类
    
    在 LangChain 1.x 中，LLMChain 已被移除。
    此类使用 RunnableSequence 提供兼容实现。
    """
    
    def __init__(
        self,
        llm: BaseChatModel,
        prompt: BasePromptTemplate,
        output_key: str = "text",
        verbose: bool = False,
        **kwargs
    ):
        self.llm = llm
        self.prompt = prompt
        self.output_key = output_key
        self.verbose = verbose
        
        # 构建 Runnable: prompt → llm → extract output
        def _extract_output(llm_response):
            content = llm_response.content if hasattr(llm_response, 'content') else str(llm_response)
            return {self.output_key: content}
        
        self._runnable = prompt | llm | RunnableLambda(_extract_output)
    
    def run(self, input_data: Dict[str, Any], callbacks=None) -> str:
        """运行 Chain 并返回文本输出"""
        config = {}
        if callbacks:
            config["callbacks"] = callbacks
        
        result = self._runnable.invoke(input_data, config)
        if isinstance(result, dict):
            return result.get(self.output_key, str(result))
        return str(result)
    
    def invoke(self, input_data: Dict[str, Any], config=None) -> Dict[str, Any]:
        """运行 Chain 并返回完整输出"""
        return self._runnable.invoke(input_data, config)
    
    def __call__(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        return self.invoke(input_data)


class SequentialChain:
    """SequentialChain 兼容类（占位）"""
    def __init__(self, chains, input_variables, output_variables, **kwargs):
        raise NotImplementedError("SequentialChain is not supported in LangChain 1.x. Use RunnableSequence instead.")


class TransformChain:
    """TransformChain 兼容类（占位）"""
    def __init__(self, input_variables, output_variables, transform, **kwargs):
        raise NotImplementedError("TransformChain is not supported in LangChain 1.x. Use RunnableLambda instead.")