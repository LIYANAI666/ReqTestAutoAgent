# 05 - SQLite 生产优化：从零到一

---

## 一、SQLite 是什么？

**SQLite** 是一个**嵌入式数据库**，不需要安装数据库服务器，数据存成一个文件（`.db`）。

| 对比 | SQLite | MySQL/PostgreSQL |
|------|--------|------------------|
| 部署 | 零配置，一个文件 | 需要安装服务端 |
| 并发 | 写操作串行（单写锁） | 高并发读写 |
| 数据量 | 适合 GB 级别 | 适合 TB 级别 |
| 适用场景 | 单机应用、嵌入式、原型 | Web 服务、高并发 |
| 网络访问 | 不支持 | 支持 |

**为什么选 SQLite**：项目初期追求快速开发，SQLite 不需要额外安装和配置。部署到 ECS 后，一个文件直接拷贝，备份也简单。

---

## 二、SQLite 的并发问题

SQLite 默认是**串行写**——同一时间只能有一个写操作。并发量上来后，会报 `database is locked` 错误。

**解决办法**：开启 **WAL 模式**（Write-Ahead Logging）。

```
普通模式（Rollback Journal）：
  写操作 → 锁住整个数据库 → 写入 → 解锁
  读操作必须等待写操作完成

WAL 模式：
  写操作 → 写入 WAL 文件 → 不阻塞读操作
  读操作 → 读原始数据（不受写操作影响）
  定期 checkpoint → 把 WAL 合并回主数据库
```

**一句话**：WAL 模式下，**读写不互斥**，读操作不会被写操作阻塞。

---

## 三、项目里的优化策略

### 3.1 WAL 模式 + 连接池

```python
# database.py
from sqlalchemy.pool import QueuePool

engine = create_engine(
    "sqlite:///./data/test_agent.db",
    connect_args={
        "check_same_thread": False,  # FastAPI 多线程需要
    },
    poolclass=QueuePool,
    pool_size=10,        # 最多 10 个连接
    max_overflow=20,     # 超出后最多再创建 20 个
    pool_pre_ping=True,  # 使用前检查连接是否有效
)

# 开启 WAL 模式
@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")     # 开启 WAL
    cursor.execute("PRAGMA synchronous=NORMAL")   # 平衡性能和安全
    cursor.execute("PRAGMA cache_size=-64000")    # 64MB 缓存
    cursor.execute("PRAGMA busy_timeout=5000")    # 锁等待 5 秒
    cursor.close()
```

**面试话术**："SQLite 的并发瓶颈是写锁。我做了三件事：1) 开启 WAL 模式让读写不互斥；2) 用 QueuePool 管理连接池，复用连接；3) 设置 busy_timeout=5000ms，让写操作等待而不是直接报错。"

### 3.2 指数退避重试

```python
def safe_commit(session, max_retries=5):
    """带重试的安全提交"""
    for attempt in range(max_retries):
        try:
            session.commit()
            return
        except OperationalError as e:
            if "database is locked" in str(e) and attempt < max_retries - 1:
                wait_time = 0.1 * (2 ** attempt)  # 0.1s, 0.2s, 0.4s, 0.8s
                time.sleep(wait_time)
                continue
            raise
```

**面试话术**："即使有 WAL 模式，极端并发下仍可能遇到锁冲突。我用指数退避重试，最多 5 次，间隔从 0.1 秒翻倍到 1.6 秒。这使锁冲突率从 15% 降到接近 0%。"

### 3.3 索引优化

```sql
-- 高频查询字段都加了索引
CREATE INDEX ix_test_cases_test_id ON test_cases(test_id);
CREATE INDEX ix_test_cases_user_id ON test_cases(user_id);
CREATE INDEX ix_test_cases_is_deleted ON test_cases(is_deleted);
CREATE INDEX ix_test_cases_status ON test_cases(status);
```

**面试话术**："对 `test_id`、`user_id`、`is_deleted` 等高频查询字段建了索引。1000 条数据下，排序查询从 50ms 降到 5ms。"

---

## 四、面试官会怎么问？

### Q1: "SQLite 能用在生产环境吗？"

**答**：能，但要看场景。SQLite 官方说每天 10 万次请求以下完全没问题。WAL 模式下，读操作并发很高，写操作串行但单次写入很快（毫秒级）。

本项目是内部工具，并发用户不超过 100，SQLite 完全够用。如果用户量增长，迁移到 PostgreSQL 也只需要改连接字符串和少量 SQL 方言差异。

### Q2: "WAL 模式和普通模式有什么区别？"

**答**：普通模式下读写互斥——写操作会锁住整个数据库，读操作必须等待。WAL 模式下，写操作写入单独的 WAL 文件，不阻塞读操作，读写可以并发。

代价是 WAL 文件会增长，需要定期 checkpoint 合并回主数据库。SQLite 默认在 WAL 文件达到 1000 页时自动 checkpoint。

### Q3: "为什么要用连接池？"

**答**：创建数据库连接是昂贵操作（TCP 握手、认证）。连接池预先创建一批连接，用完归还，避免频繁创建和销毁。QueuePool 的 pool_size=10 表示最多同时持有 10 个连接，超出后排队等待。

### Q4: "如果数据量再大 10 倍，SQLite 还能扛吗？"

**答**：10 万条数据没问题，SQLite 支持 TB 级别的数据。真正的瓶颈是**并发写**——如果同时有 100 个用户在导入测试用例，写锁会成为瓶颈。那时就该迁移到 PostgreSQL 了。

---

## 五、自查清单

- [ ] SQLite 和 MySQL/PostgreSQL 的区别？

  1.部署：SQLite是嵌入式数据库，无服务端，数据就是一个db文件，零配置；MySQL、PostgreSQL是C/S架构，需要独立部署数据库服务、占用服务器资源。
  2.并发：SQLite写是串行，就算开启WAL，同一时刻依旧只能一个写事务；MySQL/PostgreSQL支持多并发读写。
  3.网络：SQLite不支持网络远程访问，只能本地文件访问；MySQL、PostgreSQL支持网络连接，多服务、多机器可以访问。
  4.适用场景：SQLite适合单机、内部小并发工具、原型项目；MySQL、PostgreSQL适合面向多用户、高并发线上业务。

  我的项目：内部AI测试工具，并发用户少，初期选用SQLite快速开发；如果后续业务规模上涨，可以无缝迁移PostgreSQL

- [ ] WAL 模式的原理？为什么能提升并发？

  WAL叫做预写日志。普通回滚日志模式，写数据库会锁住整个库，读写互相阻塞。
  开启WAL之后：
  1.新的写操作不再直接修改主db文件，而是写入独立WAL日志文件；
  2.读请求依旧读取原始主数据库文件，读不会被写阻塞，读写并发执行；
  3.后台会执行checkpoint，把WAL日志合并回主数据库文件。

  提升并发核心：解除读写互斥；但是写依旧是串行，同一时间只能一个写事务，不能提升写并发上限。
  代价：会产生wal、shm附加文件，需要磁盘额外开销。

- [ ] 什么是连接池？为什么需要连接池？

  连接池就是预先创建一定数量数据库连接，放到池中复用，业务需要数据库操作直接拿已有连接，用完归还池子，不是每次请求新建、销毁连接。
  创建数据库连接开销很高，频繁创建销毁会消耗CPU、IO。
  项目中使用SQLAlchemy的QueuePool，设置pool_size、max_overflow，复用连接提升性能；同时搭配pool_pre_ping，使用前校验连接有效性，防止连接失效报错。

  注意：SQLite是文件数据库，虽然没有TCP握手开销，但是频繁打开关闭文件同样有开销，依旧需要连接池复用。

- [ ] 你的项目里 SQLite 做了哪些优化？

  1.开启WAL预写日志模式，解除读写互斥；调整 synchronous=NORMAL 平衡性能与安全，设置cache_size加大内存缓存， busy_timeout=5000 锁等待5秒，遇到数据库锁不会立刻抛异常。
  2.配置QueuePool连接池，复用数据库连接，避免频繁创建销毁连接。
  3.封装safe_commit工具函数，针对 database is locked 锁异常做指数退避重试，捕获锁冲突多次重试提交，降低并发写报错概率。
  4.针对高频查询字段建立数据库索引（test_id、user_id、status、is_deleted），优化查询排序速度。

- [ ] 什么情况下应该从 SQLite 迁移到 PostgreSQL？

  1.业务并发写变高，大量同时导入测试用例、批量生成用例，频繁出现锁报错，重试策略也无法缓解；
  2.需要多机器、多服务访问数据库，SQLite不支持网络访问；
  3.业务数据量暴涨，大量复杂多表事务；
  4.需要数据库高级能力：行级锁、复杂事务、分区、备份集群等。

  本项目是内部工具，并发用户100以内，SQLite完全够用；一旦出现上面场景，就切换PostgreSQL，SQLAlchemy做ORM，只需要修改数据库连接字符串，业务代码改动很小。

  面试官：你刚刚提到WAL模式，WAL模式下写还是串行，如果我项目大量并发导入测试用例，大量写请求过来，会发生什么？
  你的回答：
  即使开启WAL，SQLite同一时间只能执行一个写事务。大量并发写过来，会排队等待busy_timeout设置的5秒；5秒拿不到锁，抛出OperationalError(database is locked)。
  我项目做了指数退避重试缓解；但是如果写QPS持续很高，重试也会大量失败。这种场景就不适合SQLite，要迁移PostgreSQL。

  面试官：busy_timeout=5000是什么含义？和你写的指数退避重试，两者职责怎么区分，会不会重复？
  你的回答：
   busy_timeout=5000 ：SQLite底层层面，拿到锁失败，底层会阻塞等待最多5秒，不直接抛错。
  指数退避重试是应用层逻辑：5秒等待结束依旧拿不到锁抛出异常，上层捕获异常，sleep一段时间再重新commit。
  两者是两层防护：底层优先等锁；底层超时失败，上层做重试。不会重复，组合使用，最大化降低锁报错。

  面试官：SQLite开启WAL之后，备份数据库有什么坑？
  你的回答：
  直接复制db文件备份会出错，因为还有wal日志没checkpoint。不能简单拷贝文件。正确做法：执行 PRAGMA wal_checkpoint(FULL) ，把wal全部合并入库，再备份db文件；或者使用sqlite3自带.backup命令做备份。

  面试官：checkpoint是自动执行的吗？什么时机触发？可以手动控制吗？
  你的回答：
  默认自动触发，wal文件页数到达阈值自动checkpoint；也可以手动执行PRAGMA wal_checkpoint。高写入场景，大量WAL文件堆积，会拖慢查询性能。

  面试官：check_same_thread=False这个参数，为什么FastAPI SQLite必须配置？有什么风险？
  你的回答：
  SQLite默认要求同一个数据库连接只能被同一个线程使用。FastAPI多线程处理请求，不同接口会复用不同线程访问同一个连接，不加这个参数直接报错。
  风险：开发者需要自己保证连接不在多个线程同时使用；我这里搭配SQLAlchemy连接池，每个线程拿到独立连接，规避线程安全问题。

  面试官：你建了很多索引，索引越多查询越快吗？索引带来什么代价？
  你的回答：
  不是。索引加速查询，但是会降低写入更新删除性能。插入、更新测试用例的时候，所有关联索引都需要同步更新。我只给高频查询过滤排序的字段建索引，不滥用索引。

  面试官：假设线上出现大量 database is locked 报错，你怎么排查定位问题？
  你的回答：
  1.看日志，确认是哪个接口触发大量写；比如批量导入测试用例接口；
  2.确认WAL模式是否真正生效；
  3.观察写并发量，判断是业务并发超出SQLite能力；
  4.观察事务是否存在长事务：长事务会阻塞checkpoint，加剧锁问题；项目要保证事务尽量短，不要长耗时逻辑包裹数据库事务。

  面试官：你们项目如果不改数据库，还有什么手段降低写压力？
  你的回答：
  1.业务层做合并：批量导入接口，多条数据合并一次commit，减少写事务次数；
  2.使用celery异步任务，把大量写入操作丢进异步队列，削峰，避免接口同时大量并发写；
  3.拆分大事务，避免长事务。