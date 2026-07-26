# 工具函数 (Utils)

通用工具函数和辅助模块。

## 工具列表

| 模块 | 说明 |
|------|------|
| validators.py | 用户名/密码验证器 |
| redis_cache.py | Redis缓存管理 |
| cache_decorator.py | 缓存装饰器 |
| logger.py | 日志工具 |
| file_handler.py | 文件处理 |

## 子目录

| 目录 | 说明 |
|------|------|
| document_parser/ | 文档解析器（PDF、Word、Markdown） |
| ui_parser/ | UI元素解析器 |

## 使用示例

### 验证器
```python
from utils.validators import validate_username, validate_password

username = validate_username("user123")
password = validate_password("Password123")
```

### 缓存
```python
from utils.redis_cache import cache_set, cache_get

cache_set("key", {"data": "value"}, ttl=3600)
data = cache_get("key")
```

### 日志
```python
from utils.logger import get_logger

logger = get_logger(__name__)
logger.info("操作成功")
```
