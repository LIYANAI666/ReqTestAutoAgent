"""AI 模型配置 API"""
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from api.dependencies import get_current_user_id
from services.llm_provider_service import PROVIDER_PRESETS, get_llm_provider_service

router = APIRouter(prefix="/llm", tags=["AI模型管理"])


class ProviderCreateInput(BaseModel):
    name: str = Field(..., max_length=100, description="配置名称")
    provider: str = Field(..., description="提供商标识")
    base_url: Optional[str] = Field(default="", max_length=500)
    model_name: str = Field(default="", max_length=200)
    api_key: str = Field(default="", description="明文 API Key，仅用于入库加密")
    is_enabled: bool = True
    is_default: bool = False


class ProviderUpdateInput(BaseModel):
    name: Optional[str] = Field(default=None, max_length=100)
    provider: Optional[str] = None
    base_url: Optional[str] = Field(default=None, max_length=500)
    model_name: Optional[str] = Field(default=None, max_length=200)
    api_key: Optional[str] = Field(default=None, description="为空表示保留原密钥")
    is_enabled: Optional[bool] = None
    is_default: Optional[bool] = None


class ProviderTestInput(BaseModel):
    config_id: str


@router.get("/providers/catalog")
async def get_provider_catalog():
    """可配置的模型提供商目录（不代表已连接）"""
    return {"success": True, "data": {"providers": PROVIDER_PRESETS}}


@router.get("/providers")
async def list_providers(user_id: str = Depends(get_current_user_id)):
    service = get_llm_provider_service()
    items = service.list_configs(user_id)
    return {"success": True, "total": len(items), "data": {"items": items}}


@router.post("/providers")
async def create_provider(
    payload: ProviderCreateInput,
    user_id: str = Depends(get_current_user_id),
):
    service = get_llm_provider_service()
    try:
        created = service.create_config(user_id, payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"success": True, "message": "配置已创建", "data": {"config": created}}


@router.put("/providers/{config_id}")
async def update_provider(
    config_id: str,
    payload: ProviderUpdateInput,
    user_id: str = Depends(get_current_user_id),
):
    service = get_llm_provider_service()
    try:
        updated = service.update_config(config_id, user_id, payload.model_dump(exclude_unset=True))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"success": True, "message": "配置已更新", "data": {"config": updated}}


@router.delete("/providers/{config_id}")
async def delete_provider(config_id: str, user_id: str = Depends(get_current_user_id)):
    service = get_llm_provider_service()
    try:
        service.delete_config(config_id, user_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return {"success": True, "message": "配置已删除"}


@router.post("/providers/test")
async def test_provider(
    payload: ProviderTestInput,
    user_id: str = Depends(get_current_user_id),
) -> Dict[str, Any]:
    """使用已保存配置发起真实连通性测试"""
    service = get_llm_provider_service()
    try:
        result = service.test_connection(payload.config_id, user_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return {"success": result["status"] == "success", "data": result}


@router.get("/providers/{config_id}")
async def get_provider(config_id: str, user_id: str = Depends(get_current_user_id)):
    service = get_llm_provider_service()
    config = service.get_config(config_id, user_id)
    if not config:
        raise HTTPException(status_code=404, detail="配置不存在")
    return {"success": True, "data": {"config": config}}
