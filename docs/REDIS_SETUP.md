# Redis安装和配置指南

## Windows系统安装Redis

### 方法1：使用Memurai（推荐）
Memurai是Redis的Windows兼容版本，完全兼容Redis协议。

1. 下载Memurai：https://www.memurai.com/get-memurai
2. 安装后，Memurai会自动作为Windows服务运行
3. 默认端口：6379
4. 默认密码：无（生产环境建议设置密码）

### 方法2：使用Docker
如果你安装了Docker Desktop，可以使用以下命令启动Redis：

```powershell
docker run -d -p 6379:6379 --name redis redis:latest
```

### 方法3：使用WSL + Redis
如果你使用WSL（Windows Subsystem for Linux）：

```bash
# 在WSL中安装Redis
sudo apt update
sudo apt install redis-server

# 启动Redis服务
sudo service redis-server start

# 设置开机自启
sudo systemctl enable redis-server
```

## Linux系统安装Redis

### Ubuntu/Debian
```bash
sudo apt update
sudo apt install redis-server

# 启动服务
sudo systemctl start redis-server
sudo systemctl enable redis-server
```

### CentOS/RHEL
```bash
sudo yum install redis
# 或
sudo dnf install redis

# 启动服务
sudo systemctl start redis
sudo systemctl enable redis
```

## macOS系统安装Redis

```bash
# 使用Homebrew安装
brew install redis

# 启动服务
brew services start redis

# 或手动启动
redis-server
```

## 验证Redis安装

### 测试连接
```bash
redis-cli ping
# 应该返回: PONG
```

### 测试基本操作
```bash
redis-cli
> SET test "Hello Redis"
> GET test
> DEL test
> EXIT
```

## 配置Redis

### 设置密码（推荐）
编辑Redis配置文件（通常位于 `/etc/redis/redis.conf` 或 `C:\Program Files\Memurai\memurai.conf`）：

```conf
requirepass your_strong_password_here
```

### 修改端口
```conf
port 6379
```

### 修改最大内存
```conf
maxmemory 256mb
maxmemory-policy allkeys-lru
```

## 项目配置

### 环境变量配置
在项目根目录的 `.env` 文件中配置Redis连接：

```env
# Redis配置
REDIS_URL=redis://localhost:6379/0
REDIS_MAX_CONNECTIONS=50

# 如果设置了密码
REDIS_URL=redis://:password@localhost:6379/0

# 缓存配置
CACHE_ENABLED=True
CACHE_DEFAULT_TTL=3600
```

### 测试Redis连接
```bash
python scripts/test_redis.py
```

## Redis管理工具

### 命令行工具
```bash
# 连接Redis
redis-cli

# 查看所有键
redis-cli KEYS "*"

# 查看键的TTL
redis-cli TTL your_key

# 删除键
redis-cli DEL your_key

# 清空所有数据
redis-cli FLUSHALL
```

### 图形化工具
- **RedisInsight**: 官方免费GUI工具 https://redis.com/redis-enterprise/redis-insight/
- **Another Redis Desktop Manager**: 跨平台Redis客户端 https://github.com/qishibo/AnotherRedisDesktopManager
- **Medis**: macOS专用Redis客户端 https://github.com/luin/medis

## 常见问题

### 1. 连接被拒绝
**错误**: `Error 10061 connecting to localhost:6379`

**解决方案**:
- 确认Redis服务正在运行
- 检查端口是否正确
- 检查防火墙设置

### 2. 认证失败
**错误**: `NOAUTH Authentication required`

**解决方案**:
- 检查是否设置了密码
- 在连接字符串中包含密码：`redis://:password@localhost:6379/0`

### 3. 内存不足
**错误**: `OOM command not allowed when used memory > 'maxmemory'`

**解决方案**:
- 增加maxmemory配置
- 设置maxmemory-policy策略
- 清理不必要的键

## 生产环境建议

1. **安全性**:
   - 设置强密码
   - 禁用危险命令（FLUSHALL等）
   - 使用防火墙限制访问
   - 使用TLS加密连接

2. **性能优化**:
   - 配置适当的maxmemory
   - 选择合适的淘汰策略
   - 监控内存使用情况
   - 使用连接池

3. **高可用性**:
   - 配置Redis Sentinel
   - 使用Redis Cluster
   - 定期备份RDB文件
   - 监控服务状态

4. **监控**:
   - 监控内存使用
   - 监控连接数
   - 监控命令执行时间
   - 设置告警规则

## 项目中的使用

### 基本使用
```python
from utils.redis_cache import cache_set, cache_get, cache_delete

# 设置缓存
cache_set("user:123", {"name": "张三", "age": 30}, ttl=3600)

# 获取缓存
user_data = cache_get("user:123")

# 删除缓存
cache_delete("user:123")
```

### 使用装饰器
```python
from utils.cache_decorator import cache_result, CacheKeyBuilder

@cache_result("user_info", ttl=300)
def get_user_info(user_id: str):
    # 模拟数据库查询
    return {"id": user_id, "name": "张三"}

# 第一次调用会执行函数
user = get_user_info("123")

# 第二次调用会从缓存获取
user = get_user_info("123")
```

### 缓存键管理
```python
from utils.cache_decorator import CacheKeyBuilder

# 生成标准化的缓存键
user_key = CacheKeyBuilder.user_key("U-001")
token_key = CacheKeyBuilder.token_key("abc123")
```

## 性能基准

Redis的性能基准（基于标准硬件）：
- 读操作：~100,000 ops/sec
- 写操作：~80,000 ops/sec
- 网络延迟：< 1ms（本地）

## 更多资源

- Redis官方文档: https://redis.io/documentation
- Redis命令参考: https://redis.io/commands
- Python Redis客户端: https://redis-py.readthedocs.io/