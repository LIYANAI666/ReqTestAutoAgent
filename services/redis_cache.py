"""
Redis缓存服务
提供统一的Redis缓存操作接口，支持JSON序列化、装饰器缓存、测试用例缓存
"""
import json
import functools
from typing import Any, Optional, Dict, Callable, List

import redis
from redis.exceptions import RedisError

from config.settings import settings
from utils.logger import get_logger

logger = get_logger(__name__)


class RedisCacheService:
    """
    Redis缓存服务类

    提供统一的缓存操作接口，支持JSON序列化/反序列化。
    当Redis不可用时，优雅降级——所有操作静默返回合理默认值。
    """

    _instance: Optional["RedisCacheService"] = None

    def __init__(self):
        if RedisCacheService._instance is not None:
            raise RuntimeError("RedisCacheService是单例，请使用get_instance()获取实例")
        self._client: Optional[redis.Redis] = None
        self._initialize()

    @classmethod
    def get_instance(cls) -> "RedisCacheService":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _initialize(self):
        """初始化Redis连接"""
        try:
            redis_url = getattr(settings, 'REDIS_URL', 'redis://localhost:6379/0')
            self._client = redis.from_url(
                redis_url,
                decode_responses=True,
                socket_timeout=5,
                socket_connect_timeout=5,
                retry_on_timeout=True,
                max_connections=getattr(settings, 'REDIS_MAX_CONNECTIONS', 50)
            )
            self._client.ping()
            logger.info(f"RedisCacheService连接成功: {redis_url}")
        except Exception as e:
            logger.warning(f"RedisCacheService连接失败，缓存功能将不可用: {str(e)}")
            self._client = None

    def _is_available(self) -> bool:
        """检查Redis是否可用"""
        if self._client is None:
            return False
        try:
            self._client.ping()
            return True
        except RedisError:
            return False

    def _check_enabled(self) -> bool:
        """检查缓存是否启用"""
        return getattr(settings, 'CACHE_ENABLED', True) and self._is_available()

    def get(self, key: str) -> Optional[Any]:
        """
        获取缓存值

        Args:
            key: 缓存键

        Returns:
            缓存值，不存在或不可用时返回None
        """
        if not self._check_enabled():
            return None
        try:
            value = self._client.get(key)
            if value is None:
                return None
            return json.loads(value)
        except (json.JSONDecodeError, RedisError) as e:
            logger.warning(f"获取缓存失败 key={key}: {str(e)}")
            return None

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """
        设置缓存值

        Args:
            key: 缓存键
            value: 缓存值（将被JSON序列化）
            ttl: 过期时间（秒），None表示使用默认TTL

        Returns:
            是否设置成功
        """
        if not self._check_enabled():
            return False
        try:
            effective_ttl = ttl or getattr(settings, 'CACHE_DEFAULT_TTL', 3600)
            serialized = json.dumps(value, ensure_ascii=False, default=str)
            self._client.setex(key, effective_ttl, serialized)
            return True
        except (TypeError, RedisError) as e:
            logger.warning(f"设置缓存失败 key={key}: {str(e)}")
            return False

    def delete(self, key: str) -> bool:
        """
        删除缓存

        Args:
            key: 缓存键

        Returns:
            是否删除成功
        """
        if not self._check_enabled():
            return False
        try:
            self._client.delete(key)
            return True
        except RedisError as e:
            logger.warning(f"删除缓存失败 key={key}: {str(e)}")
            return False

    def delete_pattern(self, pattern: str) -> int:
        """
        批量删除匹配模式的缓存键

        Args:
            pattern: 键匹配模式，如 "testcase:*"

        Returns:
            删除的键数量
        """
        if not self._check_enabled():
            return 0
        try:
            keys = list(self._client.scan_iter(pattern))
            if keys:
                return self._client.delete(*keys)
            return 0
        except RedisError as e:
            logger.warning(f"批量删除缓存失败 pattern={pattern}: {str(e)}")
            return 0

    def exists(self, key: str) -> bool:
        """
        检查缓存键是否存在

        Args:
            key: 缓存键

        Returns:
            是否存在
        """
        if not self._check_enabled():
            return False
        try:
            return self._client.exists(key) > 0
        except RedisError as e:
            logger.warning(f"检查缓存存在失败 key={key}: {str(e)}")
            return False

    def clear(self) -> bool:
        """
        清空当前数据库的所有缓存

        Returns:
            是否清空成功
        """
        if not self._check_enabled():
            return False
        try:
            self._client.flushdb()
            logger.info("所有缓存已清空")
            return True
        except RedisError as e:
            logger.warning(f"清空缓存失败: {str(e)}")
            return False

    def cache_test_cases(self, user_id: str, test_type: str, cases: List[Dict[str, Any]], ttl: Optional[int] = None) -> bool:
        """
        缓存用户测试用例

        Args:
            user_id: 用户ID
            test_type: 测试类型
            cases: 测试用例列表
            ttl: 过期时间（秒）

        Returns:
            是否缓存成功
        """
        key = f"testcase:user:{user_id}:type:{test_type}"
        return self.set(key, cases, ttl)

    def get_cached_test_cases(self, user_id: str, test_type: str) -> Optional[List[Dict[str, Any]]]:
        """
        获取缓存的用户测试用例

        Args:
            user_id: 用户ID
            test_type: 测试类型

        Returns:
            缓存的测试用例列表，不存在返回None
        """
        key = f"testcase:user:{user_id}:type:{test_type}"
        return self.get(key)

    def invalidate_user_cache(self, user_id: str) -> int:
        """
        清除用户相关的所有缓存

        Args:
            user_id: 用户ID

        Returns:
            删除的键数量
        """
        pattern = f"testcase:user:{user_id}:*"
        return self.delete_pattern(pattern)


def cached(ttl: Optional[int] = None, key_prefix: str = "cache"):
    """
    缓存装饰器，自动缓存函数返回结果

    Args:
        ttl: 过期时间（秒），None表示使用默认TTL
        key_prefix: 缓存键前缀

    Example:
        @cached(ttl=300, key_prefix="user")
        def get_user(user_id: str):
            return {"id": user_id, "name": "test"}
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            if not getattr(settings, 'CACHE_ENABLED', True):
                return func(*args, **kwargs)

            service = RedisCacheService.get_instance()
            if not service._is_available():
                return func(*args, **kwargs)

            # 生成缓存键
            try:
                import hashlib
                params = {
                    'args': [str(a) for a in args],
                    'kwargs': {k: str(v) for k, v in kwargs.items()}
                }
                params_str = json.dumps(params, sort_keys=True, ensure_ascii=False)
                params_hash = hashlib.md5(params_str.encode()).hexdigest()[:12]
                cache_key = f"{key_prefix}:{func.__name__}:{params_hash}"
            except Exception:
                return func(*args, **kwargs)

            # 尝试从缓存获取
            cached_result = service.get(cache_key)
            if cached_result is not None:
                logger.debug(f"缓存命中: {cache_key}")
                return cached_result

            # 执行函数并缓存结果
            result = func(*args, **kwargs)
            if result is not None:
                service.set(cache_key, result, ttl)
            return result

        return wrapper
    return decorator


# 全局实例获取函数
def get_redis_cache_service() -> RedisCacheService:
    """获取RedisCacheService单例实例"""
    return RedisCacheService.get_instance()