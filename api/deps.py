"""
API依赖注入
提供各种API依赖的工厂函数
"""
from typing import Generator
from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from data import get_database, UnitOfWork, RepositoryFactory
from services import get_requirement_service, get_testcase_service, get_bug_service, get_change_detection_service
from integrations.vector_store import get_vector_store_manager
from utils.logger import get_logger

logger = get_logger(__name__)


def get_db() -> Generator[Session, None, None]:
    """
    获取数据库会话
    
    Yields:
        数据库会话
    """
    db = get_database()
    session = db.get_session()
    try:
        yield session
    finally:
        session.close()


def get_uow() -> Generator[UnitOfWork, None, None]:
    """
    获取工作单元
    
    Yields:
        工作单元
    """
    with UnitOfWork() as uow:
        yield uow


def get_requirement_repo(session: Session = Depends(get_db)):
    """
    获取需求仓储
    
    Args:
        session: 数据库会话
    
    Returns:
        需求仓储
    """
    return RepositoryFactory.get_requirement_repository(session)


def get_testcase_repo(session: Session = Depends(get_db)):
    """
    获取测试用例仓储
    
    Args:
        session: 数据库会话
    
    Returns:
        测试用例仓储
    """
    return RepositoryFactory.get_testcase_repository(session)


def get_bug_repo(session: Session = Depends(get_db)):
    """
    获取BUG仓储
    
    Args:
        session: 数据库会话
    
    Returns:
        BUG仓储
    """
    return RepositoryFactory.get_bug_repository(session)


def get_vector_manager():
    """
    获取向量存储管理器
    
    Returns:
        向量存储管理器
    """
    return get_vector_store_manager()


def get_req_service():
    """
    获取需求服务
    
    Returns:
        需求服务
    """
    return get_requirement_service()


def get_tc_service():
    """
    获取测试用例服务
    
    Returns:
        测试用例服务
    """
    return get_testcase_service()


def get_b_service():
    """
    获取BUG服务
    
    Returns:
        BUG服务
    """
    return get_bug_service()


def get_change_service():
    """
    获取变更检测服务
    
    Returns:
        变更检测服务
    """
    return get_change_detection_service()


class PaginationParams:
    """
    分页参数
    
    从查询参数中提取分页信息
    """
    
    def __init__(
        self,
        page: int = 1,
        page_size: int = 20
    ):
        if page < 1:
            raise HTTPException(status_code=400, detail="页码必须大于0")
        if page_size < 1 or page_size > 100:
            raise HTTPException(status_code=400, detail="每页数量必须在1-100之间")
        
        self.page = page
        self.page_size = page_size
        self.offset = (page - 1) * page_size


def get_pagination(
    page: int = 1,
    page_size: int = 20
) -> PaginationParams:
    """
    获取分页参数
    
    Args:
        page: 页码
        page_size: 每页数量
    
    Returns:
        分页参数
    """
    return PaginationParams(page=page, page_size=page_size)