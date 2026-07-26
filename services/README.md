# 业务服务层 (Service Layer)

实现核心业务逻辑，连接API层和数据层。

## 服务列表

| 服务 | 文件 | 功能 |
|------|------|------|
| AuthService | auth_service.py | 用户认证 |
| RequirementService | requirement_service.py | 需求管理 |
| TestcaseService | testcase_service.py | 测试用例管理 |
| BugService | bug_service.py | Bug管理 |
| ChangeService | change_service.py | 变更检测 |

## 设计原则

1. **单一职责**: 每个服务专注于一个业务领域
2. **依赖注入**: 通过构造函数注入Repository
3. **事务管理**: 服务层管理数据库事务

## 使用示例

```python
from services.auth_service import AuthService

# 创建服务
auth_service = AuthService(db_session)

# 用户登录
result = auth_service.login("username", "password")
```
