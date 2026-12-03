# 02 - SQLAlchemy + 三层架构：从零到一

---

## 一、这是什么？

### SQLAlchemy
Python 最流行的 **ORM**（Object Relational Mapping）。简单说就是：**用 Python 类操作数据库，不用写 SQL**。

```python
# 不用 ORM（原生 SQL）
cursor.execute("SELECT * FROM users WHERE username = 'admin'")

# 用 SQLAlchemy ORM
user = session.query(UserEntity).filter(UserEntity.username == "admin").first()
```

### 三层架构
把代码分成三层，每层只做一件事：

```
┌──────────────────────┐
│  API 路由层 (routes)  │  ← 只做：接收请求、参数校验、调用服务层、返回响应
├──────────────────────┤
│  服务层 (services)    │  ← 只做：业务逻辑、调用数据层、组装数据
├──────────────────────┤
│  数据访问层 (data)    │  ← 只做：CRUD、数据库查询、事务管理
└──────────────────────┘
```

**为什么要分层**？如果路由里直接写 SQL，改数据库就得改路由，牵一发动全身。分层后，换数据库只改数据层，业务逻辑不变。

---

## 二、为什么选 SQLAlchemy？

| 对比 | SQLAlchemy | Django ORM | 原生 SQL |
|------|-----------|------------|----------|
| 灵活性 | 高（可写原生SQL） | 中（绑定Django） | 最高 |
| 安全性 | 自动防SQL注入 | 自动防SQL注入 | 需手动处理 |
| 学习曲线 | 中高 | 低 | 低 |
| 迁移工具 | Alembic | 内置 Migration | 手动 |

**选 SQLAlchemy 的原因**：不绑定框架（FastAPI/Flask 都能用），支持复杂查询，社区最活跃。

---

## 三、项目里怎么用的？

### 3.1 实体层（Entity）[user_entity.py](file:///e:/ReqTestAutoAgent/data/entities/user_entity.py)

```python
class UserEntity(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(50), unique=True, nullable=False, index=True)
    username = Column(String(32), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)  # ← 存哈希，不存明文！
    email = Column(String(255), unique=True)
    role = Column(String(50), default="user")
    is_active = Column(Boolean, default=True)
    is_locked = Column(Boolean, default=False)            # ← 5次失败锁定
    is_deleted = Column(Boolean, default=False)           # ← 软删除
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
```

**面试话术**："每个数据库表对应一个 Entity 类，字段用 Column 定义。关键设计点：密码存 bcrypt 哈希不存明文、软删除用 is_deleted 标记、is_locked 实现登录失败锁定。"

### 3.2 仓储层（Repository）[user_repository.py](file:///e:/ReqTestAutoAgent/data/repositories/user_repository.py)

```python
class UserRepository:
    def __init__(self, session: Session):
        self.session = session

    def get_by_username(self, username: str) -> Optional[UserEntity]:
        return self.session.query(UserEntity).filter(
            UserEntity.username == username,
            UserEntity.is_deleted == False
        ).first()

    def verify_password(self, username: str, password: str) -> Optional[UserEntity]:
        user = self.get_by_username(username)
        if not user:
            return None
        # bcrypt 验证密码
        if bcrypt.checkpw(password.encode('utf-8'), user.password_hash.encode('utf-8')):
            user.failed_login_attempts = 0
            self.session.commit()
            return user
        # 失败计数
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= 5:
            user.is_locked = True
        self.session.commit()
        return None
```

**面试话术**："仓储层封装了所有数据库操作。每个 Repository 接收一个 Session，方法只做 CRUD。`verify_password` 不仅验证密码，还实现了失败计数和自动锁定——这是业务逻辑在仓储层的体现。"

### 3.3 服务层（Service）[auth_service.py](file:///e:/ReqTestAutoAgent/services/auth_service.py)

```python
class AuthService:
    def __init__(self, session: Session):
        self.session = session
        self.user_repo = UserRepository(session)  # ← 依赖注入仓储

    def login(self, username: str, password: str, ip_address: str = None) -> Dict:
        user = self.user_repo.verify_password(username, password)
        if user:
            return self._complete_login(user, ip_address)
        return {"success": False, "message": "用户名或密码错误"}

    def _complete_login(self, user: UserEntity, ip_address: str) -> Dict:
        # 生成 Token：格式为 "USER_ID.random_string"
        token = f"{user.user_id}.{secrets.token_hex(16)}"

        # 缓存到 Redis（24小时过期）
        cache_set(f"token:{token}", user.to_dict(), ttl=86400)
        cache_set(f"user:{user.user_id}", user.to_dict(), ttl=86400)

        # 更新最后登录信息
        user.last_login_at = datetime.now()
        user.last_login_ip = ip_address
        self.session.commit()

        return {"success": True, "data": {"token": token, "user": user.to_dict()}}
```

**面试话术**："服务层是业务逻辑的核心。AuthService 调用 UserRepository 完成验证，然后生成 Token、缓存到 Redis、更新登录信息。它不直接操作数据库——数据库操作都委托给仓储层。"

### 3.4 Unit of Work 模式 [unit_of_work.py](file:///e:/ReqTestAutoAgent/data/unit_of_work.py)

```python
class UnitOfWork:
    def __enter__(self):
        self._session = get_database().get_session()
        self._repositories = Repositories(
            requirements=RequirementRepository(self._session),
            test_cases=TestCaseRepository(self._session),
            bugs=BugRepository(self._session)
        )
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            self.rollback()  # 异常 → 回滚
        if self._should_close_session:
            self._session.close()
        return False

    def commit(self):
        self._session.commit()

# 使用方式
with UnitOfWork() as uow:
    uow.requirements.create(req)
    uow.test_cases.create(case)
    uow.commit()  # 要么全成功，要么全回滚
```

**面试话术**："Unit of Work 解决的核心问题是**事务边界管理**。比如创建需求 + 关联测试用例，两个操作必须在同一个事务里——要么都成功，要么都回滚。用 Python 的 `with` 语句自动管理，异常时自动回滚，比手动 try/except/rollback 更优雅。"

---

## 四、面试官会怎么问？

### Q1: "三层架构每一层具体做什么？你怎么划分的？"

**答**：我的划分标准是**单一职责**：

- **路由层**：只做"翻译"——把 HTTP 请求翻译成服务层调用，把服务层返回翻译成 HTTP 响应。不超过 10 行代码。
- **服务层**：写业务逻辑。比如登录 = 验证密码 + 生成 Token + 缓存 + 记录日志。一个服务方法对应一个业务用例。
- **数据层**：只做 CRUD。不包含任何业务判断。

**反例**：如果路由里直接写 `session.query(User).filter(...)`，那就是越层了，说明分层没做好。

### Q2: "Repository 模式和直接写 SQL 有什么区别？"

**答**：Repository 模式的好处是**可测试**和**可替换**。比如单元测试时，我可以 mock UserRepository，不连接真实数据库。如果将来换 PostgreSQL，只改 Repository 实现，Service 层不用动。

### Q3: "你项目里的软删除是怎么实现的？"

**答**：所有表都有 `is_deleted` 字段。删除操作不真正 DELETE，而是 `UPDATE SET is_deleted = True`。查询时统一加 `filter(is_deleted == False)`。好处是数据可恢复，审计日志不会断裂。

### Q4: "Unit of Work 和直接用 session.commit() 有什么区别？"

**答**：直接用 session 的问题在于——你需要在每个函数里手动管理事务。如果 A 函数调 B 函数，B 函数里 commit 了，A 函数后续出错就无法回滚。

Unit of Work 把事务边界提到了最外层，内部所有操作共享一个 session，最后由外层统一 commit。**一句话：控制事务的粒度。**

### Q5: "如果用户量大了，这个架构有什么瓶颈？"

**答**：
1. **SQLite 并发瓶颈** → 换 PostgreSQL，连接池调大
2. **Repository 层没有缓存** → 加 Redis 缓存热点数据（用户信息、常用查询）
3. **服务层同步调用** → 改成异步，用 `asyncio.gather` 并发处理

---

## 五、自查清单

- [ ] Entity、Repository、Service 分别做什么？

  Entity：数据库表实体映射类，实现ORM（Object‑Relational Mapping，对象关系映射）映射，定义数据表字段、约束。

  Repository（仓储）：仓储层，封装单表CRUD，仅负责数据库存取，不含业务逻辑。

  Service（服务层）：服务层，实现完整业务流程，调用仓储完成数据操作，处理业务规则。

- [ ] 三层架构的依赖方向是什么？（路由→服务→数据，不能反向）

  路由层 → 服务层 → 仓储层 → 实体。下层不能反向引用上层，实现代码解耦。

- [ ] 什么是软删除？为什么用软删除？

  软删除：新增 is_deleted 标识，删除操作执行update标记为True，不真实删除数据，查询过滤已标记删除的数据。
  优势：支持数据恢复、完整保留审计链路、规避外键关联删除报错。

- [ ] Unit of Work 解决了什么问题？

  统一管理事务边界，多个仓储共用同一个数据库会话，批量操作实现原子性：全部提交或异常整体回滚，解决多层函数嵌套事务混乱问题。

- [ ] bcrypt 和 MD5/SHA256 的区别？

  MD5/SHA256：通用哈希，运算快，无内置盐，易被彩虹表破解，不适合密码存储。
  bcrypt：密码专用哈希算法，自带随机盐，运算成本高，暴力破解难度大，项目用于存储密码哈希。

- [ ] 怎么防止 SQL 注入？SQLAlchemy 做了什么？

  禁止字符串拼接SQL。SQLAlchemy ORM底层使用参数化查询，隔离SQL语句与用户参数，自动防御SQL注入。

- [ ] 你的项目里有哪些表？每个表的主键和外键关系？

  1. users 用户表：主键id，唯一字段user_id，无外键
  2. requirements 需求表：主键id，外键关联users表user_id（创建人）
  3. test_cases 测试用例表：主键id，外键关联requirements表id
  4. bugs 缺陷表：主键id，外键关联test_cases表id