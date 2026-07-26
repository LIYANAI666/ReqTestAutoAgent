"""
LLM集成模块
提供LangChain封装、Prompt模板和Chain配置
"""

__version__ = "1.0.0"

# LLM客户端
from .langchain_client import (
    LLMClient,
    EmbeddingClient,
    get_llm_client,
    get_embedding_client,
    reset_clients
)

# Prompt模板管理
from .prompts import (
    PromptManager,
    get_prompt_manager
)

# Chain配置
from .chains import (
    ChainFactory,
    RequirementTestPipeline,
    get_chain_factory,
    get_requirement_test_pipeline
)

__all__ = [
    # LLM客户端
    "LLMClient",
    "EmbeddingClient",
    "get_llm_client",
    "get_embedding_client",
    "reset_clients",
    
    # Prompt模板管理
    "PromptManager",
    "get_prompt_manager",
    
    # Chain配置
    "ChainFactory",
    "RequirementTestPipeline",
    "get_chain_factory",
    "get_requirement_test_pipeline"
]