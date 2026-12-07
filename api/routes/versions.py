"""项目版本与版本资产 API

路由前缀 /api/v1，与项目路由共存：
- /projects/{project_id}/versions  版本列表与创建
- /versions/{version_id}           版本详情、修改、删除、概览
- /versions/{version_id}/assets    版本内的需求文档 / UI 原型图
"""
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from api.dependencies import get_current_user_id
from services.version_service import VersionServiceError, get_version_service
from utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(tags=["项目版本"])


class VersionCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="版本名称")
    code: Optional[str] = Field(None, max_length=50, description="版本号，如 V1.0")
    description: Optional[str] = None


class VersionUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, max_length=100)
    code: Optional[str] = Field(None, max_length=50)
    description: Optional[str] = None
    status: Optional[str] = None


def _fail(exc: VersionServiceError) -> HTTPException:
    message = str(exc)
    if "不存在" in message:
        return HTTPException(status_code=404, detail=message)
    if "无权" in message:
        return HTTPException(status_code=403, detail=message)
    return HTTPException(status_code=400, detail=message)


@router.get("/projects/{project_id}/versions")
async def list_versions(
    project_id: str,
    user_id: str = Depends(get_current_user_id),
):
    service = get_version_service()
    try:
        items = service.list_versions(project_id, user_id)
    except VersionServiceError as exc:
        raise _fail(exc)
    return {"success": True, "total": len(items), "data": {"items": items}}


@router.post("/projects/{project_id}/versions")
async def create_version(
    project_id: str,
    payload: VersionCreateRequest,
    user_id: str = Depends(get_current_user_id),
):
    service = get_version_service()
    try:
        item = service.create_version(
            project_id, user_id, payload.name, payload.code, payload.description
        )
    except VersionServiceError as exc:
        raise _fail(exc)
    return {"success": True, "message": "版本已创建", "data": item}


@router.get("/versions/{version_id}")
async def get_version(
    version_id: str,
    user_id: str = Depends(get_current_user_id),
):
    try:
        item = get_version_service().get_version(version_id, user_id)
    except VersionServiceError as exc:
        raise _fail(exc)
    return {"success": True, "data": item}


@router.put("/versions/{version_id}")
async def update_version(
    version_id: str,
    payload: VersionUpdateRequest,
    user_id: str = Depends(get_current_user_id),
):
    try:
        item = get_version_service().update_version(
            version_id,
            user_id,
            name=payload.name,
            code=payload.code,
            description=payload.description,
            status=payload.status,
        )
    except VersionServiceError as exc:
        raise _fail(exc)
    return {"success": True, "message": "版本已更新", "data": item}


@router.delete("/versions/{version_id}")
async def delete_version(
    version_id: str,
    user_id: str = Depends(get_current_user_id),
):
    try:
        result = get_version_service().delete_version(version_id, user_id)
    except VersionServiceError as exc:
        raise _fail(exc)
    return {"success": True, "message": "版本已删除", "data": result}


@router.get("/versions/{version_id}/overview")
async def version_overview(
    version_id: str,
    user_id: str = Depends(get_current_user_id),
):
    try:
        data = get_version_service().version_overview(version_id, user_id)
    except VersionServiceError as exc:
        raise _fail(exc)
    return {"success": True, "data": data}


@router.get("/versions/{version_id}/assets")
async def list_assets(
    version_id: str,
    kind: Optional[str] = None,
    user_id: str = Depends(get_current_user_id),
):
    try:
        items = get_version_service().list_assets(version_id, user_id, kind=kind)
    except VersionServiceError as exc:
        raise _fail(exc)
    return {"success": True, "total": len(items), "data": {"items": items}}


@router.post("/versions/{version_id}/assets")
async def upload_asset(
    version_id: str,
    file: UploadFile = File(...),
    kind: Optional[str] = Form(default=None),
    summary: Optional[str] = Form(default=None),
    user_id: str = Depends(get_current_user_id),
):
    content = await file.read()
    try:
        item = get_version_service().add_asset(
            version_id, user_id, file.filename or "未命名文件", content, kind=kind, summary=summary
        )
    except VersionServiceError as exc:
        raise _fail(exc)
    return {"success": True, "message": "文件已上传", "data": item}


@router.get("/assets/{asset_id}")
async def get_asset(
    asset_id: str,
    user_id: str = Depends(get_current_user_id),
):
    try:
        item = get_version_service().get_asset(asset_id, user_id)
    except VersionServiceError as exc:
        raise _fail(exc)
    return {"success": True, "data": item}


@router.get("/assets/{asset_id}/file")
async def download_asset(
    asset_id: str,
    user_id: str = Depends(get_current_user_id),
):
    try:
        path = get_version_service().asset_path(asset_id, user_id)
        item = get_version_service().get_asset(asset_id, user_id)
    except VersionServiceError as exc:
        raise _fail(exc)
    return FileResponse(
        path,
        filename=item["file_name"],
        media_type=None,
        headers={"Cache-Control": "private, max-age=60"},
    )


@router.delete("/assets/{asset_id}")
async def delete_asset(
    asset_id: str,
    user_id: str = Depends(get_current_user_id),
):
    try:
        result = get_version_service().delete_asset(asset_id, user_id)
    except VersionServiceError as exc:
        raise _fail(exc)
    return {"success": True, "message": "文件已删除", "data": result}


__all__: List[str] = ["router"]
