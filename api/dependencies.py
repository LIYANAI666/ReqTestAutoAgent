"""
API依赖注入模块
提供用户认证、数据库会话等依赖注入
"""
from typing import Dict, Optional, Generator

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from data.database import get_database
from utils.logger import get_logger

logger = get_logger(__name__)

# Bearer token安全方案
security = HTTPBearer(auto_error=False)


def get_current_user_id(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)
) -> str:
    """
    从Bearer Token中提取当前用户ID

    验证Authorization头中的Bearer Token，返回用户ID。

    Args:
        request: FastAPI请求对象
        credentials: HTTP Bearer认证凭据

    Returns:
        用户ID字符串

    Raises:
        HTTPException: 401 未认证或Token无效
    """
    token = None

    # 优先从HTTPBearer获取
    if credentials:
        token = credentials.credentials
    else:
        # 从Authorization头手动提取
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]

    if not token:
        logger.warning("未提供认证Token")
        raise HTTPException(
            status_code=401,
            detail="未提供认证Token，请先登录"
        )

    # 使用AuthService验证Token
    try:
        from data.database import get_session
        from services.auth_service import AuthService

        db_session = get_session()
        try:
            auth_service = AuthService(db_session)
            user_data = auth_service.verify_token(token)

            if not user_data:
                raise HTTPException(
                    status_code=401,
                    detail="Token无效或已过期，请重新登录"
                )

            user_id = user_data.get('user_id')
            if not user_id:
                raise HTTPException(
                    status_code=401,
                    detail="Token中未包含用户ID"
                )

            # 将用户信息注入到request.state
            request.state.user_id = user_id
            request.state.user_data = user_data

            return user_id
        finally:
            db_session.close()

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Token验证失败: {str(e)}")
        raise HTTPException(
            status_code=401,
            detail="Token验证失败，请重新登录"
        )


def get_current_user(
    request: Request,
    user_id: str = Depends(get_current_user_id)
) -> Dict:
    """
    获取当前完整用户信息

    Args:
        request: FastAPI请求对象
        user_id: 当前用户ID（由get_current_user_id提供）

    Returns:
        用户信息字典

    Raises:
        HTTPException: 401 未认证
    """
    user_data = getattr(request.state, 'user_data', None)
    if not user_data:
        # 如果request.state中没有，尝试从数据库获取
        try:
            from data.database import get_session
            from services.auth_service import AuthService

            db_session = get_session()
            try:
                auth_service = AuthService(db_session)
                # 从token中重新获取
                auth_header = request.headers.get("Authorization", "")
                if auth_header.startswith("Bearer "):
                    token = auth_header[7:]
                    user_data = auth_service.verify_token(token)
            finally:
                db_session.close()
        except Exception as e:
            logger.error(f"获取用户信息失败: {str(e)}")
            raise HTTPException(
                status_code=401,
                detail="无法获取用户信息"
            )

    if not user_data:
        raise HTTPException(
            status_code=401,
            detail="用户信息不存在"
        )

    return user_data


def get_db_session(request: Request) -> Generator[Session, None, None]:
    """
    获取数据库会话依赖

    Args:
        request: FastAPI请求对象

    Yields:
        SQLAlchemy数据库会话
    """
    db = get_database()
    session = db.get_session()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()