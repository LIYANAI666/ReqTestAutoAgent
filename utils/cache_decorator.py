"""
缓存装饰器
为服务层方法提供缓存功能
"""
import functools
from typing import Callable, Any, Optional
from utils.redis_cache import get_redis, cache_get, cache_set
from config.settings import get_settings
from utils.logger import get_logger

logger = get_logger(__name__)

settings = get_settings()


def cache_result(key_prefix: str, ttl: Optional[int] = None, key_func: Optional[Callable] = None):
    """
    缓存方法结果的装饰器
    
    Args:
        key_prefix: 缓存键前缀
        ttl: 过期时间（秒），None表示使用默认配置
        key_func: 自定义键生成函数，接收方法参数返回缓存键
    
    Example:
        @cache_result("user_info", ttl=300)
        def get_user(user_id: str):
            return db.query(User).filter(User.id == user_id).first()
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            # 检查缓存是否启用
            if not getattr(settings, 'CACHE_ENABLED', True):
                return func(*args, **kwargs)
            
            # 生成缓存键
            if key_func:
                cache_key = key_func(*args, **kwargs)
            else:
                # 默认键生成策略：前缀 + 方法名 + 参数哈希
                import hashlib
                import json
                params_str = json.dumps({
                    'args': str(args),
                    'kwargs': {k: str(v) for k, v in kwargs.items()}
                }, sort_keys=True)
                params_hash = hashlib.md5(params_str.encode()).hexdigest()[:8]
                cache_key = f"{key_prefix}:{func.__name__}:{params_hash}"
            
            # 尝试从缓存获取
            cached_result = cache_get(cache_key)
            if cached_result is not None:
                logger.debug(f"缓存命中: {cache_key}")
                return cached_result
            
            # 执行方法
            try:
                result = func(*args, **kwargs)
                
                # 缓存结果
                if result is not None:
                    cache_ttl = ttl or getattr(settings, 'CACHE_DEFAULT_TTL', 3600)
                    cache_set(cache_key, result, cache_ttl)
                    logger.debug(f"缓存设置: {cache_key}, ttl={cache_ttl}")
                
                return result
            except Exception as e:
                logger.error(f"方法执行失败: {func.__name__}, error={str(e)}")
                raise
        
        return wrapper
    return decorator


def cache_invalidate(key_prefix: str, key_func: Optional[Callable] = None):
    """
    缓存失效装饰器
    在方法执行后清除相关缓存
    
    Args:
        key_prefix: 缓存键前缀
        key_func: 自定义键生成函数
    
    Example:
        @cache_invalidate("user_info")
        def update_user(user_id: str, data: dict):
            return db.query(User).filter(User.id == user_id).update(data)
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            # 执行方法
            result = func(*args, **kwargs)
            
            # 清除缓存
            try:
                redis_client = get_redis()
                if key_func:
                    cache_key = key_func(*args, **kwargs)
                    redis_client.delete(cache_key)
                else:
                    # 删除所有匹配前缀的缓存
                    redis_client.delete_pattern(f"{key_prefix}:*")
                logger.debug(f"缓存清除: {key_prefix}")
            except Exception as e:
                logger.warning(f"缓存清除失败: {key_prefix}, error={str(e)}")
            
            return result
        return wrapper
    return decorator


class CacheKeyBuilder:
    """缓存键构建器"""
    
    @staticmethod
    def user_key(user_id: str) -> str:
        """用户缓存键"""
        return f"user:{user_id}"
    
    @staticmethod
    def user_list_key(page: int = 1, size: int = 10, **filters) -> str:
        """用户列表缓存键"""
        import hashlib
        import json
        params_str = json.dumps({'page': page, 'size': size, 'filters': filters}, sort_keys=True)
        params_hash = hashlib.md5(params_str.encode()).hexdigest()[:8]
        return f"user_list:{params_hash}"
    
    @staticmethod
    def token_key(token: str) -> str:
        """Token缓存键"""
        return f"token:{token}"
    
    @staticmethod
    def requirement_key(requirement_id: str) -> str:
        """需求缓存键"""
        return f"requirement:{requirement_id}"
    
    @staticmethod
    def testcase_key(testcase_id: str) -> str:
        """测试用例缓存键"""
        return f"testcase:{testcase_id}"
    
    @staticmethod
    def testcase_list_key(page: int = 1, size: int = 10, **filters) -> str:
        """测试用例列表缓存键"""
        import hashlib
        import json
        params_str = json.dumps({'page': page, 'size': size, 'filters': filters}, sort_keys=True)
        params_hash = hashlib.md5(params_str.encode()).hexdigest()[:8]
        return f"testcase_list:{params_hash}"
    
    @staticmethod
    def dashboard_key(user_id: str) -> str:
        """仪表板缓存键"""
        return f"dashboard:{user_id}"
    
    @staticmethod
    def sms_code_key(phone: str) -> str:
        """短信验证码缓存键"""
        return f"sms_code:{phone}"
    
    @staticmethod
    def sms_rate_limit_key(phone: str) -> str:
        """短信发送频率限制缓存键"""
        return f"sms_rate_limit:{phone}"
    
    @staticmethod
    def sms_hourly_key(phone: str) -> str:
        """短信每小时发送次数缓存键"""
        return f"sms_hourly:{phone}"
    
    @staticmethod
    def email_code_key(email: str) -> str:
        """邮箱验证码缓存键"""
        return f"email_code:{email}"
    
    @staticmethod
    def email_rate_limit_key(email: str) -> str:
        """邮箱发送频率限制缓存键"""
        return f"email_rate_limit:{email}"
    
    @staticmethod
    def email_hourly_key(email: str) -> str:
        """邮箱每小时发送次数缓存键"""
        return f"email_hourly:{email}"
    
    @staticmethod
    def captcha_key(key: str) -> str:
        """验证码缓存键"""
        return f"captcha:{key}"