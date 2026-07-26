"""
Redis缓存功能测试脚本
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.redis_cache import get_redis, cache_set, cache_get, cache_delete, cache_exists
from utils.cache_decorator import cache_result, CacheKeyBuilder
import time

def test_basic_operations():
    """测试基本缓存操作"""
    print("=" * 50)
    print("测试基本缓存操作")
    print("=" * 50)
    
    redis = get_redis()
    
    # 测试设置和获取
    print("\n1. 测试设置和获取缓存")
    cache_set("test_key", "test_value", ttl=10)
    value = cache_get("test_key")
    print(f"   设置: test_key = test_value")
    print(f"   获取: test_key = {value}")
    assert value == "test_value", "缓存值不匹配"
    print("   [OK] 测试通过")
    
    # 测试JSON数据
    print("\n2. 测试JSON数据缓存")
    json_data = {"name": "张三", "age": 30, "skills": ["Python", "Java"]}
    cache_set("user_data", json_data, ttl=10)
    cached_data = cache_get("user_data")
    print(f"   设置: user_data = {json_data}")
    print(f"   获取: user_data = {cached_data}")
    assert cached_data == json_data, "JSON数据不匹配"
    print("   [OK] 测试通过")
    
    # 测试对象缓存
    print("\n3. 测试对象缓存")
    class User:
        def __init__(self, id, name):
            self.id = id
            self.name = name
        
        def __eq__(self, other):
            return self.id == other.id and self.name == other.name
    
    user_obj = User(1, "李四")
    cache_set("user_obj", user_obj, ttl=10)
    cached_obj = cache_get("user_obj")
    print(f"   设置: user_obj = User(id={user_obj.id}, name={user_obj.name})")
    print(f"   获取: user_obj = User(id={cached_obj.id}, name={cached_obj.name})")
    assert cached_obj.id == user_obj.id and cached_obj.name == user_obj.name, "对象数据不匹配"
    print("   [OK] 测试通过")
    
    # 测试删除
    print("\n4. 测试删除缓存")
    cache_delete("test_key")
    exists = cache_exists("test_key")
    print(f"   删除: test_key")
    print(f"   检查: test_key 存在 = {exists}")
    assert not exists, "缓存删除失败"
    print("   [OK] 测试通过")


def test_cache_decorator():
    """测试缓存装饰器"""
    print("\n" + "=" * 50)
    print("测试缓存装饰器")
    print("=" * 50)
    
    call_count = 0
    
    @cache_result("expensive_operation", ttl=10)
    def expensive_computation(x: int, y: int) -> int:
        """模拟耗时计算"""
        nonlocal call_count
        call_count += 1
        print(f"   执行计算: {x} + {y} = {x + y}")
        return x + y
    
    print("\n1. 测试缓存装饰器")
    print("   第一次调用（应该执行计算）")
    result1 = expensive_computation(5, 3)
    print(f"   结果: {result1}, 调用次数: {call_count}")
    
    print("\n   第二次调用（应该从缓存获取）")
    result2 = expensive_computation(5, 3)
    print(f"   结果: {result2}, 调用次数: {call_count}")
    
    assert result1 == result2 == 8, "计算结果不正确"
    assert call_count == 1, "缓存未生效，方法被多次调用"
    print("   [OK] 测试通过")


def test_cache_key_builder():
    """测试缓存键构建器"""
    print("\n" + "=" * 50)
    print("测试缓存键构建器")
    print("=" * 50)
    
    print("\n1. 测试各种缓存键生成")
    user_key = CacheKeyBuilder.user_key("U-001")
    print(f"   用户键: {user_key}")
    
    token_key = CacheKeyBuilder.token_key("abc123")
    print(f"   Token键: {token_key}")
    
    requirement_key = CacheKeyBuilder.requirement_key("REQ-001")
    print(f"   需求键: {requirement_key}")
    
    testcase_key = CacheKeyBuilder.testcase_key("TC-001")
    print(f"   测试用例键: {testcase_key}")
    
    user_list_key = CacheKeyBuilder.user_list_key(page=1, size=10, role="admin")
    print(f"   用户列表键: {user_list_key}")
    
    print("   [OK] 测试通过")


def test_cache_expiration():
    """测试缓存过期"""
    print("\n" + "=" * 50)
    print("测试缓存过期")
    print("=" * 50)
    
    print("\n1. 测试短期缓存过期")
    cache_set("short_ttl", "short_value", ttl=2)
    print("   设置缓存: short_ttl, TTL=2秒")
    
    value = cache_get("short_ttl")
    print(f"   立即获取: {value}")
    assert value == "short_value", "缓存值不正确"
    
    print("   等待3秒...")
    time.sleep(3)
    
    value = cache_get("short_ttl")
    print(f"   3秒后获取: {value}")
    assert value is None, "缓存未过期"
    print("   [OK] 测试通过")


def test_redis_availability():
    """测试Redis可用性"""
    print("\n" + "=" * 50)
    print("测试Redis可用性")
    print("=" * 50)
    
    redis = get_redis()
    available = redis.is_available()
    print(f"\nRedis可用性: {available}")
    
    if available:
        print("   [OK] Redis服务正常")
    else:
        print("   [WARN] Redis服务不可用，将使用内存缓存")


def main():
    """主测试函数"""
    print("\n" + "=" * 50)
    print("开始Redis缓存功能测试")
    print("=" * 50)
    
    try:
        # 测试Redis可用性
        test_redis_availability()
        
        # 测试基本操作
        test_basic_operations()
        
        # 测试缓存装饰器
        test_cache_decorator()
        
        # 测试缓存键构建器
        test_cache_key_builder()
        
        # 测试缓存过期
        test_cache_expiration()
        
        print("\n" + "=" * 50)
        print("[OK] 所有测试通过！")
        print("=" * 50)
        
    except Exception as e:
        print(f"\n[ERROR] 测试失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())