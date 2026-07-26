"""
数据库配置和连接管理
提供数据库连接、会话管理等基础功能
"""
from typing import Any, Dict, List, Optional, Generator
from contextlib import contextmanager
from dataclasses import dataclass
import os
import time
import functools

from sqlalchemy import create_engine, Engine, event
from sqlalchemy.orm import sessionmaker, Session, declarative_base
from sqlalchemy.exc import OperationalError

from config.settings import get_settings
from utils.logger import get_logger

logger = get_logger(__name__)

# 加载.env文件
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# 获取配置
settings = get_settings()

# 创建基类
Base = declarative_base()


@dataclass
class DatabaseConfig:
    """
    数据库配置
    
    封装数据库连接配置
    """
    url: str                         # 数据库URL
    pool_size: int = 10             # 连接池大小
    max_overflow: int = 20          # 最大溢出
    pool_timeout: int = 30          # 连接超时
    pool_recycle: int = 3600        # 连接回收时间
    echo: bool = False             # 是否打印SQL


class Database:
    """
    数据库连接管理
    
    单例模式，管理数据库连接和会话
    """
    
    _instance: Optional["Database"] = None
    _engine: Optional[Engine] = None
    _session_factory: Optional[sessionmaker] = None
    
    def __init__(self, config: Optional[DatabaseConfig] = None):
        """
        初始化数据库
        
        Args:
            config: 数据库配置
        """
        if Database._instance is not None:
            raise RuntimeError("Database是单例，请使用get_database()获取实例")
        
        self._config = config or self._create_config()
        self._initialize()
    
    @classmethod
    def get_instance(cls) -> "Database":
        """
        获取数据库单例实例
        
        Returns:
            Database实例
        """
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance
    
    def _create_config(self) -> DatabaseConfig:
        """
        从配置文件创建数据库配置
        
        Returns:
            数据库配置
        """
        # 优先使用settings中的配置，确保.env文件被正确加载
        database_url = getattr(settings, 'DATABASE_URL', None) or os.getenv(
            "DATABASE_URL",
            f"sqlite:///{os.path.join(os.getcwd(), 'data', 'test_agent.db')}"
        )
        
        return DatabaseConfig(
            url=database_url,
            pool_size=settings.DATABASE_POOL_SIZE if hasattr(settings, 'DATABASE_POOL_SIZE') else 10,
            max_overflow=settings.DATABASE_MAX_OVERFLOW if hasattr(settings, 'DATABASE_MAX_OVERFLOW') else 20,
            echo=settings.DEBUG if hasattr(settings, 'DEBUG') else False
        )
    
    def _initialize(self):
        """初始化数据库连接"""
        try:
            # 根据数据库类型创建引擎
            if self._config.url.startswith("sqlite"):
                # SQLite配置 - 使用WAL模式支持并发读写
                self._engine = create_engine(
                    self._config.url,
                    echo=self._config.echo,
                    connect_args={
                        "check_same_thread": False,
                        "timeout": 30,  # 等待锁超时30秒
                    },
                    pool_size=10,
                    max_overflow=20,
                    pool_timeout=60,
                    pool_pre_ping=True
                )
                # 启用WAL模式，允许并发读写
                from sqlalchemy import event
                @event.listens_for(self._engine, "connect")
                def set_sqlite_pragma(dbapi_connection, connection_record):
                    cursor = dbapi_connection.cursor()
                    cursor.execute("PRAGMA journal_mode=WAL")
                    cursor.execute("PRAGMA busy_timeout=5000")
                    cursor.close()
            else:
                # PostgreSQL/MySQL配置
                self._engine = create_engine(
                    self._config.url,
                    pool_size=self._config.pool_size,
                    max_overflow=self._config.max_overflow,
                    pool_timeout=self._config.pool_timeout,
                    pool_recycle=self._config.pool_recycle,
                    pool_pre_ping=True,
                    echo=self._config.echo
                )
            
            # 创建会话工厂
            self._session_factory = sessionmaker(
                bind=self._engine,
                autocommit=False,
                autoflush=False
            )
            
            logger.info(f"数据库连接初始化成功: {self._config.url}")
        
        except Exception as e:
            logger.error(f"数据库连接初始化失败: {str(e)}")
            raise
    
    @property
    def engine(self) -> Engine:
        """获取数据库引擎"""
        if self._engine is None:
            self._initialize()
        return self._engine
    
    @property
    def session_factory(self) -> sessionmaker:
        """获取会话工厂"""
        if self._session_factory is None:
            self._initialize()
        return self._session_factory
    
    def get_session(self) -> Session:
        """
        获取数据库会话
        
        Returns:
            数据库会话
        """
        return self.session_factory()
    
    @contextmanager
    def session_scope(self) -> Generator[Session, None, None]:
        """
        获取会话上下文管理器
        
        Yields:
            数据库会话
        
        Example:
            with db.session_scope() as session:
                session.query(Model).all()
        """
        session = self.get_session()
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"数据库会话异常: {str(e)}")
            raise
        finally:
            session.close()
    
    def create_all(self):
        """创建所有表"""
        try:
            Base.metadata.create_all(bind=self._engine)
            logger.info("数据库表创建成功")
        except Exception as e:
            logger.error(f"创建数据库表失败: {str(e)}")
            raise
    
    def drop_all(self):
        """删除所有表"""
        try:
            Base.metadata.drop_all(bind=self._engine)
            logger.info("数据库表删除成功")
        except Exception as e:
            logger.error(f"删除数据库表失败: {str(e)}")
            raise
    
    def get_connection_info(self) -> Dict[str, Any]:
        """
        获取数据库连接信息
        
        Returns:
            连接信息
        """
        return {
            "url": self._config.url.split("@")[-1] if "@" in self._config.url else self._config.url,
            "pool_size": self._config.pool_size,
            "max_overflow": self._config.max_overflow,
            "pool_timeout": self._config.pool_timeout,
            "pool_recycle": self._config.pool_recycle
        }


# 全局数据库实例获取函数
def get_database() -> Database:
    """
    获取数据库实例
    
    Returns:
        Database实例
    """
    return Database.get_instance()


# 全局会话获取函数
def get_session() -> Session:
    """
    获取数据库会话
    
    Returns:
        数据库会话
    """
    return get_database().get_session()


def safe_commit(session: Session, max_retries: int = 5, base_delay: float = 0.1):
    """
    带重试的安全提交，兼容SQLite并发写入冲突
    
    Args:
        session: 数据库会话
        max_retries: 最大重试次数
        base_delay: 基础延迟（秒），每次重试延迟递增
    """
    for attempt in range(max_retries):
        try:
            session.commit()
            return
        except OperationalError as e:
            session.rollback()
            if "database is locked" in str(e).lower() and attempt < max_retries - 1:
                logger.warning(f"SQLite写入冲突，提交重试 {attempt + 1}/{max_retries}")
                time.sleep(base_delay * (attempt + 1))
                continue
            raise
        except Exception:
            session.rollback()
            raise


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    """
    会话上下文管理器（带重试机制，兼容SQLite并发写入）
    
    Yields:
        数据库会话
    """
    db = get_database()
    session = db.get_session()
    try:
        yield session
        safe_commit(session)
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()