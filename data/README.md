# 数据访问层 (Data Layer)

数据库实体定义和数据访问操作。

## 目录结构

| 目录 | 说明 |
|------|------|
| entities/ | SQLAlchemy实体定义 |
| repositories/ | 数据仓库（CRUD操作） |

## 实体 (entities/)

| 实体 | 说明 |
|------|------|
| UserEntity | 用户实体 |
| LoginLogEntity | 登录日志 |
| TestCaseEntity | 测试用例 |

## 仓库 (repositories/)

| 仓库 | 说明 |
|------|------|
| UserRepository | 用户数据操作 |
| RequirementRepository | 需求数据操作 |
| TestcaseRepository | 测试用例操作 |
| BugRepository | Bug数据操作 |

## 使用示例

```python
from data.repositories.user_repository import UserRepository

# 创建仓库
user_repo = UserRepository(db_session)

# 查询用户
user = user_repo.get_by_username("admin")

# 创建用户
new_user = user_repo.create(
    username="newuser",
    password="password123"
)
```
