"""演示模式接口

只读：返回预置数据集，不调用模型、不写数据库、不产生任何副作用。
"""
from typing import Any, Dict

from fastapi import APIRouter

from services.demo_service import get_demo_dataset

router = APIRouter(prefix="/api/v1/demo", tags=["演示模式"])


@router.get("/dataset", summary="演示数据集")
def demo_dataset() -> Dict[str, Any]:
    return {"success": True, "data": get_demo_dataset()}
