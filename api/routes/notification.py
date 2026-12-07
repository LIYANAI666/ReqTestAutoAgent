"""站内通知接口

全部接口都按当前登录用户隔离：只能读写自己的通知。
访客（role=guest）同样有自己的通知空间。
"""
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from api.dependencies import get_current_user_id
from services.notification_service import NotificationService, get_notification_service

router = APIRouter(prefix="/api/v1/notifications", tags=["通知中心"])


class MarkReadRequest(BaseModel):
    ids: List[str] = Field(default_factory=list, description="要标记为已读的通知 ID")


@router.get("", summary="通知列表")
def list_notifications(
    only_unread: bool = Query(default=False, description="只看未读"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user_id: str = Depends(get_current_user_id),
    service: NotificationService = Depends(get_notification_service),
) -> Dict[str, Any]:
    return {
        "success": True,
        "data": service.list_notifications(
            user_id, only_unread=only_unread, limit=limit, offset=offset
        ),
    }


@router.get("/unread-count", summary="未读数量")
def unread_count(
    user_id: str = Depends(get_current_user_id),
    service: NotificationService = Depends(get_notification_service),
) -> Dict[str, Any]:
    return {"success": True, "data": {"unread": service.unread_count(user_id)}}


@router.post("/read-all", summary="全部标记为已读")
def mark_all_read(
    user_id: str = Depends(get_current_user_id),
    service: NotificationService = Depends(get_notification_service),
) -> Dict[str, Any]:
    updated = service.mark_all_read(user_id)
    return {"success": True, "data": {"updated": updated, "unread": 0}}


@router.post("/read", summary="批量标记为已读")
def mark_read_batch(
    payload: MarkReadRequest,
    user_id: str = Depends(get_current_user_id),
    service: NotificationService = Depends(get_notification_service),
) -> Dict[str, Any]:
    updated = 0
    for notification_id in payload.ids:
        if service.mark_read(user_id, notification_id):
            updated += 1
    return {
        "success": True,
        "data": {"updated": updated, "unread": service.unread_count(user_id)},
    }


@router.post("/{notification_id}/read", summary="标记单条为已读")
def mark_read(
    notification_id: str,
    user_id: str = Depends(get_current_user_id),
    service: NotificationService = Depends(get_notification_service),
) -> Dict[str, Any]:
    if not service.mark_read(user_id, notification_id):
        raise HTTPException(status_code=404, detail="通知不存在")
    return {
        "success": True,
        "data": {"unread": service.unread_count(user_id)},
    }


@router.delete("/{notification_id}", summary="删除单条通知")
def delete_notification(
    notification_id: str,
    user_id: str = Depends(get_current_user_id),
    service: NotificationService = Depends(get_notification_service),
) -> Dict[str, Any]:
    if not service.delete(user_id, notification_id):
        raise HTTPException(status_code=404, detail="通知不存在")
    return {"success": True, "data": {"unread": service.unread_count(user_id)}}


@router.delete("", summary="清空已读通知")
def clear_read(
    user_id: str = Depends(get_current_user_id),
    service: NotificationService = Depends(get_notification_service),
) -> Dict[str, Any]:
    removed = service.clear_read(user_id)
    return {"success": True, "data": {"removed": removed}}
