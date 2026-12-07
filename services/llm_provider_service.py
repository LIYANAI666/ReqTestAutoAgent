"""
AI 模型配置服务
- API Key 使用 Fernet 加密后入库，接口只返回掩码
- 连接测试使用各提供商兼容的 /chat/completions 最小请求
"""
import base64
import hashlib
import time
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

import requests
from cryptography.fernet import Fernet, InvalidToken

from config.settings import settings
from utils.network_guard import UnsafeUrlError, validate_outbound_url
from utils.llm_errors import classify_llm_error

# 提供商预设（前端左侧列表使用，仅代表可配置类型，不代表已连接）
# 运行时统一走 OpenAI 兼容的 /chat/completions，所以这里列出的都必须是兼容接口。
PROVIDER_PRESETS: List[Dict[str, Any]] = [
    {
        "provider": "openai",
        "name": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-4o-mini",
        "status": "available",
    },
    {
        "provider": "gemini",
        "name": "Google Gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "default_model": "gemini-2.0-flash",
        "status": "available",
    },
    {
        "provider": "qwen",
        "name": "通义千问",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "default_model": "qwen-plus",
        "status": "available",
    },
    {
        "provider": "doubao",
        "name": "豆包（火山方舟）",
        "base_url": "https://ark.cn-beijing.volces.com/api/v3",
        "default_model": "doubao-pro-32k",
        "status": "available",
    },
    {
        "provider": "deepseek",
        "name": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "default_model": "deepseek-chat",
        "status": "available",
    },
    {
        "provider": "moonshot",
        "name": "Kimi（月之暗面）",
        "base_url": "https://api.moonshot.cn/v1",
        "default_model": "moonshot-v1-8k",
        "status": "available",
    },
    {
        "provider": "zhipu",
        "name": "智谱 GLM",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "default_model": "glm-4-flash",
        "status": "available",
    },
    {
        "provider": "siliconflow",
        "name": "硅基流动 SiliconFlow",
        "base_url": "https://api.siliconflow.cn/v1",
        "default_model": "Qwen/Qwen2.5-72B-Instruct",
        "status": "available",
    },
    {
        "provider": "openrouter",
        "name": "OpenRouter（聚合）",
        "base_url": "https://openrouter.ai/api/v1",
        "default_model": "",
        "status": "available",
    },
    {
        "provider": "custom",
        "name": "其他模型（自定义 / OpenAI 兼容）",
        "base_url": "",
        "default_model": "",
        "status": "available",
        "is_custom": True,
    },
    {
        "provider": "ollama",
        "name": "Ollama 本地模型",
        "base_url": "http://localhost:11434/v1",
        "default_model": "",
        "status": "planned",
    },
]


def _preset(provider: str) -> Optional[Dict[str, Any]]:
    for item in PROVIDER_PRESETS:
        if item["provider"] == provider:
            return item
    return None


class LLMProviderService:
    """模型配置的增删改查与连接测试"""

    def __init__(self) -> None:
        digest = hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest()
        self._fernet = Fernet(base64.urlsafe_b64encode(digest))

    # ---------- 密钥处理 ----------
    def encrypt_key(self, api_key: str) -> str:
        return self._fernet.encrypt(api_key.encode("utf-8")).decode("utf-8")

    def decrypt_key(self, cipher_text: Optional[str]) -> str:
        if not cipher_text:
            return ""
        try:
            return self._fernet.decrypt(cipher_text.encode("utf-8")).decode("utf-8")
        except (InvalidToken, ValueError):
            return ""

    @staticmethod
    def mask_key(api_key: str) -> str:
        key = (api_key or "").strip()
        if not key:
            return ""
        if len(key) <= 8:
            return "****"
        return f"{key[:4]}****{key[-4:]}"

    # ---------- 查询 ----------
    def list_configs(self, user_id: str) -> List[Dict[str, Any]]:
        from data import session_scope
        from data.entities.llm_provider_entity import LLMProviderConfigEntity

        with session_scope() as session:
            rows = (
                session.query(LLMProviderConfigEntity)
                .filter(LLMProviderConfigEntity.user_id == user_id)
                .order_by(
                    LLMProviderConfigEntity.is_default.desc(),
                    LLMProviderConfigEntity.created_at.asc(),
                )
                .all()
            )
            return [row.to_dict() for row in rows]

    def get_config(self, config_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        from data import session_scope
        from data.entities.llm_provider_entity import LLMProviderConfigEntity

        with session_scope() as session:
            row = (
                session.query(LLMProviderConfigEntity)
                .filter_by(id=config_id, user_id=user_id)
                .first()
            )
            return row.to_dict() if row else None

    # ---------- 写入 ----------
    def create_config(self, user_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        from data import session_scope
        from data.entities.llm_provider_entity import LLMProviderConfigEntity

        provider = payload.get("provider") or "custom"
        api_key = (payload.get("api_key") or "").strip()
        if not api_key:
            raise ValueError("API Key 不能为空")
        effective_base_url = payload.get("base_url") or (_preset(provider) or {}).get("base_url", "")
        self._validate_base_url(effective_base_url)

        with session_scope() as session:
            if payload.get("is_default"):
                self._clear_default(session, user_id)

            entity = LLMProviderConfigEntity(
                id=str(uuid.uuid4()),
                user_id=user_id,
                name=payload.get("name") or provider,
                provider=provider,
                base_url=effective_base_url,
                model_name=payload.get("model_name") or "",
                api_key_encrypted=self.encrypt_key(api_key),
                key_mask=self.mask_key(api_key),
                is_enabled=bool(payload.get("is_enabled", True)),
                is_default=bool(payload.get("is_default", False)),
                last_test_status="untested",
                created_at=datetime.now(),
                updated_at=datetime.now(),
            )
            session.add(entity)
            session.flush()
            return entity.to_dict()

    def update_config(self, config_id: str, user_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        from data import session_scope
        from data.entities.llm_provider_entity import LLMProviderConfigEntity

        with session_scope() as session:
            entity = (
                session.query(LLMProviderConfigEntity)
                .filter_by(id=config_id, user_id=user_id)
                .first()
            )
            if not entity:
                raise LookupError("配置不存在")

            if payload.get("is_default"):
                self._clear_default(session, user_id, exclude_id=config_id)

            if payload.get("name") is not None:
                entity.name = payload["name"]
            if payload.get("provider") is not None:
                entity.provider = payload["provider"]

            # 连接参数一变，旧的测试结论就不再成立：
            # 换了 Key / 地址 / 模型还显示「连接成功」等于给用户一个假绿灯。
            invalidated = False
            if payload.get("base_url") is not None:
                self._validate_base_url(payload["base_url"])
                if (payload["base_url"] or "") != (entity.base_url or ""):
                    invalidated = True
                entity.base_url = payload["base_url"]
            if payload.get("model_name") is not None:
                if (payload["model_name"] or "") != (entity.model_name or ""):
                    invalidated = True
                entity.model_name = payload["model_name"]
            if payload.get("is_enabled") is not None:
                entity.is_enabled = bool(payload["is_enabled"])
            if payload.get("is_default") is not None:
                entity.is_default = bool(payload["is_default"])

            # 空 API Key 表示保留原密钥
            api_key = (payload.get("api_key") or "").strip()
            if api_key:
                entity.api_key_encrypted = self.encrypt_key(api_key)
                entity.key_mask = self.mask_key(api_key)
                invalidated = True

            if invalidated:
                entity.last_test_status = "untested"
                entity.last_test_message = None
                entity.last_test_latency_ms = None
                entity.last_tested_at = None

            entity.updated_at = datetime.now()
            session.flush()
            return entity.to_dict()

    def delete_config(self, config_id: str, user_id: str) -> None:
        from data import session_scope
        from data.entities.llm_provider_entity import LLMProviderConfigEntity

        with session_scope() as session:
            entity = (
                session.query(LLMProviderConfigEntity)
                .filter_by(id=config_id, user_id=user_id)
                .first()
            )
            if not entity:
                raise LookupError("配置不存在")
            session.delete(entity)

    @staticmethod
    def _clear_default(session, user_id: str, exclude_id: Optional[str] = None) -> None:
        from data.entities.llm_provider_entity import LLMProviderConfigEntity

        query = session.query(LLMProviderConfigEntity).filter_by(user_id=user_id, is_default=True)
        if exclude_id:
            query = query.filter(LLMProviderConfigEntity.id != exclude_id)
        for row in query.all():
            row.is_default = False

    # ---------- 连接测试 ----------
    def test_connection(self, config_id: str, user_id: str) -> Dict[str, Any]:
        from data import session_scope
        from data.entities.llm_provider_entity import LLMProviderConfigEntity

        with session_scope() as session:
            entity = (
                session.query(LLMProviderConfigEntity)
                .filter_by(id=config_id, user_id=user_id)
                .first()
            )
            if not entity:
                raise LookupError("配置不存在")

            api_key = self.decrypt_key(entity.api_key_encrypted)
            base_url = (entity.base_url or "").rstrip("/")
            model_name = entity.model_name

            if not api_key:
                result = {
                    "status": "failed",
                    "message": "未保存有效的 API Key",
                    "latency_ms": None,
                }
            elif not base_url or not model_name:
                result = {
                    "status": "failed",
                    "message": "请先填写 Base URL 与模型名称",
                    "latency_ms": None,
                }
            else:
                try:
                    validate_outbound_url(
                        base_url,
                        allow_private=settings.ALLOW_PRIVATE_LLM_ENDPOINTS,
                    )
                except UnsafeUrlError as exc:
                    result = {
                        "status": "failed",
                        "message": str(exc),
                        "latency_ms": None,
                    }
                else:
                    result = self._probe(base_url, api_key, model_name)

            entity.last_test_status = result["status"]
            entity.last_test_message = result["message"]
            entity.last_test_latency_ms = result.get("latency_ms")
            entity.last_tested_at = datetime.now()
            entity.updated_at = datetime.now()
            session.flush()

            result["tested_at"] = entity.last_tested_at.isoformat()
            return result

    @staticmethod
    def _validate_base_url(base_url: str) -> None:
        """保存前校验 Base URL，阻止内网/本机地址（SSRF）。"""
        if not base_url:
            return
        validate_outbound_url(
            base_url,
            allow_private=settings.ALLOW_PRIVATE_LLM_ENDPOINTS,
            resolve=False,
        )

    @staticmethod
    def _chat_endpoint(base_url: str) -> str:
        """把用户填的 Base URL 归一化成 chat 补全地址。

        有人填到版本段（``.../v1``），也有人直接粘完整地址
        （``.../v1/chat/completions``），两种都要能用，否则「其他模型」一填完整地址就
        变成 ``.../chat/completions/chat/completions``。
        """
        url = (base_url or "").strip().rstrip("/")
        if not url:
            return ""
        if url.endswith("/chat/completions"):
            return url
        return f"{url}/chat/completions"

    @staticmethod
    def _probe(base_url: str, api_key: str, model_name: str) -> Dict[str, Any]:
        url = LLMProviderService._chat_endpoint(base_url)
        payload = {
            "model": model_name,
            "messages": [{"role": "user", "content": "ping"}],
            "max_tokens": 1,
            "stream": False,
        }
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        started = time.perf_counter()
        try:
            response = requests.post(url, json=payload, headers=headers, timeout=20)
            latency = int((time.perf_counter() - started) * 1000)
        except requests.Timeout:
            return {
                "status": "failed",
                "message": "请求超时（20s）",
                "latency_ms": None,
                "code": "timeout",
                "hint": "模型在 20 秒内未响应，请检查网络或更换响应更快的模型。",
            }
        except requests.RequestException as exc:
            info = classify_llm_error(exc)
            return {
                "status": "failed",
                "message": f"网络请求失败：{exc}",
                "latency_ms": None,
                "code": info.code,
                "hint": info.hint,
            }

        if response.status_code < 400:
            return {"status": "success", "message": "连接成功", "latency_ms": latency}

        body = (response.text or "")[:300]
        # 用错误分类器给出可操作提示：402 余额不足 / 401 密钥无效 / 429 限流
        # 等，避免前端只显示 "HTTP 402: {...}" 这种用户看不懂的原始报文。
        info = classify_llm_error(f"HTTP {response.status_code}: {body}")
        return {
            "status": "failed",
            "message": f"HTTP {response.status_code}：{body}",
            "latency_ms": latency,
            "code": info.code,
            "title": info.title,
            "hint": info.hint,
            "action": info.action,
        }


_service: Optional[LLMProviderService] = None


def get_llm_provider_service() -> LLMProviderService:
    global _service
    if _service is None:
        _service = LLMProviderService()
    return _service
