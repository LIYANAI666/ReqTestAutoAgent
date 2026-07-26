"""
集成模块
包含LLM集成、外部服务集成等
"""

__version__ = "1.0.0"

from .llm import (
    LLMClient,
    EmbeddingClient,
    get_llm_client,
    get_embedding_client,
    reset_clients,
    PromptManager,
    get_prompt_manager,
    ChainFactory,
    RequirementTestPipeline,
    get_chain_factory,
    get_requirement_test_pipeline
)

__all__ = [
    "LLMClient",
    "EmbeddingClient",
    "get_llm_client",
    "get_embedding_client",
    "reset_clients",
    "PromptManager",
    "get_prompt_manager",
    "ChainFactory",
    "RequirementTestPipeline",
    "get_chain_factory",
    "get_requirement_test_pipeline"
]