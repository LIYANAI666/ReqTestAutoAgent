"""
Redis缓存管理模块
提供Redis连接和缓存操作功能
"""
import json
import pickle
from typing import Any, Optional, Union
from datetime import datetime, timedelta
import redis
from config.settings import get_settings
from utils.logger import get_logger

logger = get_logger(__name__)

# 获取配置
settings = get_settings()


class RedisCache:
    """
    Redis缓存管理类
    
    提供统一的缓存操作接口，支持字符串、JSON、对象等数据类型的缓存
    当Redis不可用时，自动使用内存缓存作为后备
    """
    
    _instance: Optional["RedisCache"] = None
    _client: Optional[redis.Redis] = None
    _memory_cache: dict = {}  # 内存缓存后备
    
    def __init__(self):
        """初始化Redis连接"""
        if RedisCache._instance is not None:
            raise RuntimeError("RedisCache是单例，请使用get_instance()获取实例")
        
        self._initialize()
    
    @classmethod
    def get_instance(cls) -> "RedisCache":
        """
        获取Redis单例实例
        
        Returns:
            RedisCache实例
        """
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance
    
    def _initialize(self):
        """初始化Redis连接"""
        try:
            # 从环境变量读取Redis配置
            redis_url = getattr(settings, 'REDIS_URL', 'redis://localhost:6379/0')
            
            # 创建Redis客户端
            self._client = redis.from_url(
                redis_url,
                decode_responses=False,  # 不自动解码，支持pickle序列化
                socket_timeout=5,
                socket_connect_timeout=5,
                retry_on_timeout=True,
                max_connections=getattr(settings, 'REDIS_MAX_CONNECTIONS', 50)
            )
            
            # 测试连接
            self._client.ping()
            logger.info(f"Redis连接初始化成功: {redis_url}")
            
        except Exception as e:
            logger.warning(f"Redis连接初始化失败: {str(e)}，将使用内存缓存")
            self._client = None
    
    @property
    def client(self) -> Optional[redis.Redis]:
        """获取Redis客户端"""
        if self._client is None:
            self._initialize()
        return self._client
    
    def is_available(self) -> bool:
        """
        检查Redis是否可用
        
        Returns:
            Redis是否可用
        """
        try:
            if self._client is None:
                return False
            self._client.ping()
            return True
        except Exception as e:
            logger.warning(f"Redis不可用: {str(e)}")
            return False
    
    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """
        设置缓存
        
        Args:
            key: 缓存键
            value: 缓存值（支持字符串、字典、对象等）
            ttl: 过期时间（秒），None表示永不过期
        
        Returns:
            是否设置成功
        """
        if self.is_available():
            try:
                # 序列化数据
                if isinstance(value, (str, int, float, bool)):
                    serialized_value = str(value)
                elif isinstance(value, (dict, list)):
                    serialized_value = json.dumps(value, ensure_ascii=False)
                else:
                    # 使用pickle序列化对象
                    serialized_value = pickle.dumps(value)
                
                # 设置缓存
                if ttl is not None:
                    result = self._client.setex(key, ttl, serialized_value)
                else:
                    result = self._client.set(key, serialized_value)
                
                logger.debug(f"Redis缓存设置成功: key={key}, ttl={ttl}")
                return result
                
            except Exception as e:
                logger.error(f"Redis缓存设置失败: key={key}, error={str(e)}")
                # 降级到内存缓存
                logger.warning("降级到内存缓存")
        
        # 使用内存缓存作为后备
        try:
            # 存储值和过期时间
            if isinstance(value, (dict, list)):
                cached_value = json.dumps(value, ensure_ascii=False)
            else:
                cached_value = str(value)
            
            self._memory_cache[key] = {
                'value': cached_value,
                'expire_at': (datetime.now() + timedelta(seconds=ttl)).timestamp() if ttl else None
            }
            logger.debug(f"内存缓存设置成功: key={key}, ttl={ttl}")
            return True
        except Exception as e:
            logger.error(f"内存缓存设置失败: key={key}, error={str(e)}")
            return False
    
    def get(self, key: str) -> Optional[Any]:
        """
        获取缓存
        
        Args:
            key: 缓存键
        
        Returns:
            缓存值，不存在返回None
        """
        if self.is_available():
            try:
                value = self._client.get(key)
                
                if value is None:
                    return None
                
                # 尝试反序列化
                try:
                    # 尝试JSON反序列化
                    return json.loads(value)
                except (json.JSONDecodeError, UnicodeDecodeError):
                    try:
                        # 尝试pickle反序列化
                        return pickle.loads(value)
                    except Exception:
                        # 返回原始字符串
                        return value.decode('utf-8') if isinstance(value, bytes) else value
                        
            except Exception as e:
                logger.error(f"Redis缓存获取失败: key={key}, error={str(e)}")
                # 降级到内存缓存
                logger.warning("降级到内存缓存")
        
        # 使用内存缓存作为后备
        try:
            cached_item = self._memory_cache.get(key)
            if cached_item is None:
                return None
            
            # 检查是否过期
            expire_at = cached_item.get('expire_at')
            if expire_at is not None and datetime.now().timestamp() > expire_at:
                # 已过期，删除
                del self._memory_cache[key]
                return None
            
            # 返回缓存值
            value = cached_item.get('value')
            if value is None:
                return None
            
            # 尝试JSON反序列化
            try:
                return json.loads(value)
            except (json.JSONDecodeError, TypeError):
                # 返回原始字符串
                return value
                
        except Exception as e:
            logger.error(f"内存缓存获取失败: key={key}, error={str(e)}")
            return None
    
    def delete(self, key: str) -> bool:
        """
        删除缓存
        
        Args:
            key: 缓存键
        
        Returns:
            是否删除成功
        """
        success = False
        
        if self.is_available():
            try:
                result = self._client.delete(key)
                success = result > 0
                logger.debug(f"Redis缓存删除成功: key={key}")
            except Exception as e:
                logger.error(f"Redis缓存删除失败: key={key}, error={str(e)}")
        
        # 同时删除内存缓存
        try:
            if key in self._memory_cache:
                del self._memory_cache[key]
                success = True
                logger.debug(f"内存缓存删除成功: key={key}")
            return success
        except Exception as e:
            logger.error(f"内存缓存删除失败: key={key}, error={str(e)}")
            return success
    
    def delete_pattern(self, pattern: str) -> int:
        """
        批量删除匹配模式的缓存
        
        Args:
            pattern: 键模式（如 "user:*"）
        
        Returns:
            删除的键数量
        """
        if not self.is_available():
            return 0
        
        try:
            keys = self._client.keys(pattern)
            if keys:
                count = self._client.delete(*keys)
                logger.debug(f"批量删除缓存成功: pattern={pattern}, count={count}")
                return count
            return 0
        except Exception as e:
            logger.error(f"批量删除缓存失败: pattern={pattern}, error={str(e)}")
            return 0
    
    def exists(self, key: str) -> bool:
        """
        检查缓存是否存在
        
        Args:
            key: 缓存键
        
        Returns:
            缓存是否存在
        """
        if not self.is_available():
            return False
        
        try:
            return self._client.exists(key) > 0
        except Exception as e:
            logger.error(f"缓存检查失败: key={key}, error={str(e)}")
            return False
    
    def expire(self, key: str, ttl: int) -> bool:
        """
        设置缓存过期时间
        
        Args:
            key: 缓存键
            ttl: 过期时间（秒）
        
        Returns:
            是否设置成功
        """
        if not self.is_available():
            return False
        
        try:
            result = self._client.expire(key, ttl)
            logger.debug(f"缓存过期时间设置成功: key={key}, ttl={ttl}")
            return result
        except Exception as e:
            logger.error(f"缓存过期时间设置失败: key={key}, error={str(e)}")
            return False
    
    def ttl(self, key: str) -> int:
        """
        获取缓存剩余过期时间
        
        Args:
            key: 缓存键
        
        Returns:
            剩余过期时间（秒），-1表示永不过期，-2表示不存在
        """
        if not self.is_available():
            return -2
        
        try:
            return self._client.ttl(key)
        except Exception as e:
            logger.error(f"获取缓存过期时间失败: key={key}, error={str(e)}")
            return -2
    
    def clear(self) -> bool:
        """
        清空所有缓存
        
        Returns:
            是否清空成功
        """
        if not self.is_available():
            return False
        
        try:
            self._client.flushdb()
            logger.info("所有缓存已清空")
            return True
        except Exception as e:
            logger.error(f"清空缓存失败: error={str(e)}")
            return False
    
    def get_or_set(self, key: str, func, ttl: Optional[int] = None) -> Any:
        """
        获取缓存，如果不存在则执行函数并缓存结果
        
        Args:
            key: 缓存键
            func: 获取数据的函数
            ttl: 过期时间（秒）
        
        Returns:
            缓存值或函数执行结果
        """
        # 尝试从缓存获取
        cached_value = self.get(key)
        if cached_value is not None:
            return cached_value
        
        # 执行函数获取数据
        try:
            value = func()
            
            # 缓存结果
            if value is not None:
                self.set(key, value, ttl)
            
            return value
        except Exception as e:
            logger.error(f"执行函数失败: key={key}, error={str(e)}")
            raise


# 全局Redis实例获取函数
def get_redis() -> RedisCache:
    """
    获取Redis实例
    
    Returns:
        RedisCache实例
    """
    return RedisCache.get_instance()


# 便捷函数
def cache_set(key: str, value: Any, ttl: Optional[int] = None) -> bool:
    """设置缓存"""
    return get_redis().set(key, value, ttl)


def cache_get(key: str) -> Optional[Any]:
    """获取缓存"""
    return get_redis().get(key)


def cache_delete(key: str) -> bool:
    """删除缓存"""
    return get_redis().delete(key)


def cache_exists(key: str) -> bool:
    """检查缓存是否存在"""
    return get_redis().exists(key)