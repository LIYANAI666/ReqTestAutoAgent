"""
工作单元模式实现
提供事务管理和仓储协调
"""
from typing import Optional, Callable, Any
from contextlib import contextmanager
from dataclasses import dataclass

from sqlalchemy.orm import Session

from data.database import get_database
from data.entities.requirement_entity import RequirementModel
from data.entities.bug_entity import BugModel
from data.repositories.requirement_repository import RequirementRepository
from data.repositories.testcase_repository import TestCaseRepository, TestCaseModel
from data.repositories.bug_repository import BugRepository
from integrations.vector_store import get_vector_store_manager
from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class Repositories:
    """
    仓储容器
    
    封装所有仓储实例
    """
    requirements: RequirementRepository
    test_cases: TestCaseRepository
    bugs: BugRepository


class UnitOfWork:
    """
    工作单元
    
    管理数据库事务和仓储协调
    """
    
    def __init__(self, session: Optional[Session] = None):
        """
        初始化工作单元
        
        Args:
            session: 数据库会话（可选）
        """
        self._session = session
        self._should_close_session = False
        self._repositories: Optional[Repositories] = None
    
    def __enter__(self) -> "UnitOfWork":
        """进入上下文"""
        if self._session is None:
            self._session = get_database().get_session()
            self._should_close_session = True
        
        # 初始化仓储
        vector_store = None
        try:
            vector_manager = get_vector_store_manager()
            if "requirements" in vector_manager.list_collections():
                vector_store = vector_manager.get_collection("requirements")
        except Exception as e:
            logger.warning(f"获取向量存储失败: {str(e)}")
        
        self._repositories = Repositories(
            requirements=RequirementRepository(self._session, vector_store),
            test_cases=TestCaseRepository(self._session, vector_store),
            bugs=BugRepository(self._session, vector_store)
        )
        
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        """退出上下文"""
        if exc_type is not None:
            # 发生异常，回滚
            self.rollback()
            logger.error(f"事务回滚: {exc_val}")
        
        if self._should_close_session and self._session:
            self._session.close()
        
        return False  # 不抑制异常
    
    def commit(self):
        """提交事务"""
        if self._session:
            self._session.commit()
            logger.debug("事务已提交")
    
    def rollback(self):
        """回滚事务"""
        if self._session:
            self._session.rollback()
            logger.debug("事务已回滚")
    
    @property
    def requirements(self) -> RequirementRepository:
        """获取需求仓储"""
        if self._repositories is None:
            raise RuntimeError("请使用with语句管理工作单元")
        return self._repositories.requirements
    
    @property
    def test_cases(self) -> TestCaseRepository:
        """获取测试用例仓储"""
        if self._repositories is None:
            raise RuntimeError("请使用with语句管理工作单元")
        return self._repositories.test_cases
    
    @property
    def bugs(self) -> BugRepository:
        """获取BUG仓储"""
        if self._repositories is None:
            raise RuntimeError("请使用with语句管理工作单元")
        return self._repositories.bugs
    
    def get_session(self) -> Session:
        """获取会话"""
        if self._session is None:
            raise RuntimeError("请使用with语句管理工作单元")
        return self._session


@contextmanager
def unit_of_work() -> UnitOfWork:
    """
    工作单元上下文管理器
    
    Yields:
        UnitOfWork实例
    
    Example:
        with unit_of_work() as uow:
            req = uow.requirements.get_by_id("123")
            uow.test_cases.create(test_case)
            uow.commit()
    """
    uow = UnitOfWork()
    try:
        yield uow
        uow.commit()
    except Exception as e:
        uow.rollback()
        raise


def transactional(func: Callable) -> Callable:
    """
    事务装饰器
    
    将函数包装为事务性执行
    
    Args:
        func: 要装饰的函数
    
    Returns:
        装饰后的函数
    
    Example:
        @transactional
        def create_requirement_and_cases(requirement, cases):
            with unit_of_work() as uow:
                uow.requirements.create(requirement)
                for case in cases:
                    uow.test_cases.create(case)
    """
    def wrapper(*args, **kwargs) -> Any:
        with unit_of_work() as uow:
            return func(*args, **kwargs)
    return wrapper


class RepositoryFactory:
    """
    仓储工厂
    
    根据需要创建特定类型的仓储
    """
    
    _vector_stores = {}
    
    @classmethod
    def get_requirement_repository(cls, session: Optional[Session] = None) -> RequirementRepository:
        """
        获取需求仓储
        
        Args:
            session: 数据库会话
        
        Returns:
            RequirementRepository实例
        """
        if session is None:
            session = get_database().get_session()
        
        vector_store = None
        try:
            manager = get_vector_store_manager()
            vector_store = manager.get_collection("requirements")
        except Exception:
            pass
        
        return RequirementRepository(session, vector_store)
    
    @classmethod
    def get_testcase_repository(cls, session: Optional[Session] = None) -> TestCaseRepository:
        """
        获取测试用例仓储
        
        Args:
            session: 数据库会话
        
        Returns:
            TestCaseRepository实例
        """
        if session is None:
            session = get_database().get_session()
        
        vector_store = None
        try:
            manager = get_vector_store_manager()
            vector_store = manager.get_collection("testcases")
        except Exception:
            pass
        
        return TestCaseRepository(session, vector_store)
    
    @classmethod
    def get_bug_repository(cls, session: Optional[Session] = None) -> BugRepository:
        """
        获取BUG仓储
        
        Args:
            session: 数据库会话
        
        Returns:
            BugRepository实例
        """
        if session is None:
            session = get_database().get_session()
        
        vector_store = None
        try:
            manager = get_vector_store_manager()
            vector_store = manager.get_collection("bugs")
        except Exception:
            pass
        
        return BugRepository(session, vector_store)