# 01 - FastAPI 后端框架：从零到一

---

## 一、这是什么？

**FastAPI** 是一个 Python 的现代 Web 框架，用来写后端 API。它的核心卖点是：

- **快**：性能接近 Node.js/Go，因为底层用了 Starlette（异步）+ Pydantic（数据校验）
- **自动生成 API 文档**：写完代码就有 Swagger UI（`/docs`）和 ReDoc（`/redoc`）
- **类型安全**：用 Python 类型注解自动做请求/响应校验

### 一句话理解

> FastAPI = Flask 的简洁 + Django 的功能 + 自动文档 + 异步支持

---

## 二、为什么选它而不是 Flask/Django？

| 对比维度 | FastAPI | Flask | Django |
|----------|---------|-------|--------|
| 异步支持 | 原生 async/await | 需要插件 | 3.1+ 才支持 |
| API 文档 | 自动生成 Swagger | 需要手写或插件 | 需要 DRF（Django的第三方插件库） |
| 数据校验 | Pydantic（类型注解） | 手动或 WTForms | Serializer |
| 学习曲线 | 中 | 低 | 高 |
| 适合场景 | API 服务、微服务 | 小项目、原型 | 全栈大项目 |

**选 FastAPI 的原因**：本项目是纯 API 服务（前后端分离），不需要 Django 的模板和 ORM 全家桶，也不满足于 Flask 的手动文档和校验。

---

## 三、项目里怎么用的？

### 3.1 应用入口 [api/main.py](file:///e:/ReqTestAutoAgent/api/main.py)

```python
# 创建应用
app = FastAPI(
    title="需求驱动的测试用例智能生成Agent",
    version="1.0.0",
    lifespan=lifespan  # 启动/关闭时的操作
)

# 注册路由（每个功能模块一个文件）
app.include_router(auth.router, prefix="/api/v1")
app.include_router(testcases.router, prefix="/api/v1")
app.include_router(requirement.router, prefix="/api/v1")
```

**关键概念**：`include_router` 把不同功能拆到不同文件，避免所有代码堆在一个文件里。

### 3.2 生命周期管理 [Lifespan](file:///e:/ReqTestAutoAgent/api/main.py#L23-L57)

```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时：初始化数据库、向量存储
    db = get_database()
    db.create_all()
    init_default_collections()

    yield  # ← 应用运行期间

    # 关闭时：清理资源
    logger.info("应用关闭中...")
```

**面试话术**："我用 lifespan 管理应用启动和关闭，启动时初始化数据库表结构和向量存储，关闭时清理连接池。比传统的 `@app.on_event("startup")` 更优雅，因为可以用 async context manager。"

### 3.3 中间件 [Middleware](file:///e:/ReqTestAutoAgent/api/main.py#L84-L147)

```python
# CORS 中间件：允许前端跨域请求
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://223.4.179.237"],
    allow_credentials=True,
    allow_methods=["*"],
)

# 自定义 Token 认证中间件
@app.middleware("http")
async def auth_token_middleware(request: Request, call_next):
    if request.url.path.startswith("/api/v1/"):
        if not is_public_path(request.url.path):
            auth_header = request.headers.get("Authorization")
            if not auth_header or not auth_header.startswith("Bearer "):
                return JSONResponse(status_code=401, content={"message": "未登录"})
    return await call_next(request)
```

**面试话术**："我写了两个中间件：CORS （跨域资源共享）解决前后端跨域问题（浏览器有同源策略安全规则，协议，域名，端口，任意一个不一样叫做跨域），自定义 Token 中间件做全局认证——除了登录/注册等公开接口，所有 `/api/v1/` 下的请求都必须带 Bearer Token。这样不用在每个路由里重复写认证逻辑。"

浏览器存在同源策略安全限制，当前端页面地址与后端接口的端口，协议或者域名有任意一项不一致时，就会触发跨域，此时请求能够发送到后端但是浏览器会拦截后端返回的数据，在前后端分离项目中，这种现象尤为普遍，为了避免这类现象的产生，我们引入了CORS跨域资源共享中间件,通过配置信任的前端来源，告知浏览器允许该前端跨域调用服务接口，从而解决这个问题。



### 3.4 路由示例 [路由](file:///e:/ReqTestAutoAgent/api/routes/auth.py)

```python
@router.post("/login", response_model=LoginResponse)
async def login(request: LoginRequest, session: Session = Depends(get_session)):
    """
    用户登录接口
    - 验证用户名密码
    - 生成 Token 并缓存到 Redis
    - 记录登录日志
    """
    auth_service = AuthService(session)
    result = auth_service.login(request.username, request.password)
    if not result["success"]:
        raise HTTPException(status_code=401, detail=result["message"])
    return result
```

**关键概念**：
- `Depends(get_session)` — FastAPI 的依赖注入，自动获取数据库会话
- `response_model=LoginResponse` — 自动校验响应格式
- `HTTPException` — 标准 HTTP 错误返回

---

## 四、面试官会怎么问？

### Q1: "FastAPI 的异步是怎么实现的？"

**答**：FastAPI 底层用 Starlette，Starlette 用 Python 的 `asyncio` 事件循环。当请求到达时，如果是 `async def` 路由，就在事件循环中调度执行。关键是——**如果路由里没有真正的异步操作（如数据库查询用了同步驱动），async 反而会增加开销**。

我们项目里数据库查询用的是 SQLAlchemy 同步模式，所以路由是 `def` 而不是 `async def`。AI 调用部分用了 `asyncio.gather()` 并发调用多个 Agent，那里才是真正的异步。

### Q2: "Pydantic 在这个项目里做了什么？"

**答**：两个地方——
1. **请求体校验**：`LoginRequest` 定义 `username: str, password: str`，如果前端传了数字类型，FastAPI 自动返回 422 错误，不用我写 `if not isinstance(...)` 
2. **响应体序列化**：`response_model=LoginResponse` 自动把 ORM 对象转成 JSON，过滤掉不该暴露的字段（如 `password_hash`）

### Q3: "依赖注入 Depends 的原理是什么？"

**答**：FastAPI 在启动时分析路由函数的参数，如果参数有 `Depends()`，就调用那个函数获取返回值注入。它是**惰性求值**的——只在请求到达时才执行，可以嵌套依赖。

```python
# 嵌套依赖示例
def get_session():      # 底层：获取数据库连接
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()

def get_current_user_id(request: Request):  # 中层：解析 Token 获取 user_id
    token = request.headers.get("Authorization").replace("Bearer ", "")
    return verify_token(token)["user_id"]

@router.get("/testcases")
async def list_testcases(
    user_id: str = Depends(get_current_user_id),  # 依赖 get_current_user_id
    session: Session = Depends(get_session)        # 依赖 get_session
):
    ...
```

### Q4: "你的项目里 FastAPI 有哪些地方你觉得用得好，哪些地方还可以改进？"

**答**：
- **用得好**：依赖注入解耦了认证和业务逻辑，中间件统一处理了 Token 校验，`lifespan` 管理了资源生命周期
- **可改进**：应该把同步的数据库操作也改成异步（用 `asyncpg` + `SQLAlchemy async`），这样路由可以统一用 `async def`，配合 `asyncio.gather` 并发处理多个请求

---

## 五、学习资源

| 资源 | 链接 | 说明 |
|------|------|------|
| 官方文档 | https://fastapi.tiangolo.com/ | 必读，写得非常好 |
| 实训 | 本项目 `api/` 目录 | 对着代码理解每个概念 |
| 进阶 | https://fastapi.tiangolo.com/advanced/ | 中间件、依赖注入深入 |

---

## 六、自查清单

学完这部分后，你应该能回答：

- [ ] FastAPI 和 Flask/Django 的区别？为什么选 FastAPI？
- [ ] 什么是中间件？你项目里写了哪些中间件？

中间件是介于客户端与后端接口路由之间的一层处理逻辑，HTTP请求在到达后端接口之前以及后端响应数据在返回客户端之前，都会经过中间件，所以我们可以运用中间件统一对请求和响应做一些预处理，抽取通用功能，避免在接口中写重复的代码。

在我的测试用例agent项目里，我实现，引用了两类中间件。

第一类是CORS跨域资源共享中间件，他是由FastAPI底层的Sterlette框架提供 ，用来解决前后端分离项目带来的浏览器跨域问题，配置信任的前端域名，允许前端跨域访问后端接口。

第二类是我自己开发的Token认证中间件，他的作用是进行登录鉴权，统一拦截全部/api/v1下的接口，对登录与注册这类公开接口直接放行，其余接口强制校验请求头中的Bearer Token,校验失败则直接返回401未登录。通过这种方式统一处理鉴权逻辑，避免在各个接口中都重复编写鉴权代码。

追问：

**为什么你使用中间件，而不使用FastApi的depends依赖注入做权鉴？**

两种方案都可行。
Depends适合颗粒度灵活控制，可以给单个接口单独配置权限；
中间件是全局拦截，适合统一基础登录校验。我项目里先用中间件完成统一登录鉴权，后续如果需要区分角色权限，可以在接口层搭配Depends细化控制。

**Bearer是什么意思？**

Bearer 代表持有者令牌，标准规范，代表谁持有这个Token，就代表谁的身份。前端请求头格式固定：
 Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9

**Token存在哪里？**

本项目登录成功生成Token，存入Redis；中间件只做格式校验，真实业务里还需要额外查询Redis，判断Token是否过期、是否有效。

**中间件执行顺序是怎样的？**

FastAPI中，中间件按照注册顺序，先注册先执行。请求来时从上到下；返回响应时逆序执行。我的项目先注册CORS，再注册Token鉴权中间件。

 **鉴权除了中间件，还可以用什么方式？二者优劣？**

还可以使用FastAPI的Depends依赖注入。
中间件适合全局统一规则（全员登录校验）；
Depends更加灵活，可以针对单个接口、分组接口差异化控制权限（比如区分普通用户/管理员接口）。
我的项目使用中间件做基础登录校验，如果后续需要角色权限区分，可以搭配Depends实现。

**中间件和Redis、消息队列这类中间件名字一样，是一回事吗？（极易挖坑！）**

不是同一个概念！名词重名。
Redis、RabbitMQ属于基础设施中间件；
FastAPI里的Middleware中间件，是Web框架层面的请求拦截组件，二者完全不一样。

- [ ] Pydantic 是做什么的？在你项目里怎么用的？

  Pydantic是Python的数据校验库，依靠类型注解，自动完成请求、响应的数据校验、类型转换。FastAPI底层就是依赖Pydantic实现参数校验。

  在我的项目中：


  1. 定义请求模型：比如 LoginRequest ，用来接收前端提交的登录账号密码，自动校验字段类型、长度，参数非法直接返回错误，不用手写大量if判断。

  2. 定义响应模型：例如 LoginResponse ，约束接口返回给前端的数据结构，过滤敏感字段。

  3. 结合FastAPI，接口入参直接写Pydantic模型，框架自动解析JSON、完成校验。

     **Pydantic v1 和 v2有什么区别？**

     v2底层改用Rust实现，性能大幅提升；API大体兼容，部分配置写法有改动。FastAPI新版本默认使用Pydantic v2

     **response_model的作用是什么？**

     第一，约束返回数据格式；第二，可以过滤模型中的敏感字段，比如不会把数据库用户密码返回给前端。

- [ ] Depends 依赖注入的原理？你项目里怎么用的？

  Depends是FastAPI的依赖注入机制。原理：把公共逻辑抽成函数，接口通过 Depends() 声明依赖，框架会自动执行这个函数，把返回值注入到接口参数。实现逻辑复用。

  项目使用场景：


  1. get_session ，数据库会话依赖，每个接口需要数据库连接时，Depends自动获取session，请求结束自动关闭会话，不用每个接口手动创建、释放连接。

  2. 我全局登录校验放在中间件；如果后续需要做接口粒度权限控制，也可以用Depends实现。

     **Depends和中间件鉴权怎么选择？**

     中间件作用于全部请求，适合全局统一校验；Depends作用于接口函数，粒度更细，可以给某几个接口单独加权限，灵活区分管理员、普通用户。两者可以搭配使用。

- [ ] async def 和 def 路由的区别？你的项目里用的哪种？

  -  async def ：异步路由函数，交给Starlette异步事件循环执行，适合IO密集任务：数据库查询、Redis调用、HTTP网络请求，不会阻塞事件循环。

  -  def ：同步普通函数，FastAPI会把它丢到线程池运行，适合CPU密集型计算。

  我的项目大量调用Redis、数据库、大模型API，属于IO密集型，所以路由全部使用 async def 异步写法。

  **async接口里面能不能调用同步库？**

  可以直接调用同步代码，但会阻塞整个异步事件循环，影响整体接口吞吐量。如果必须调用同步阻塞代码，需要用 asyncio.to_thread() 丢到线程池执行。

- [ ] lifespan 和 on_event 的区别？

  @app.on_event("startup") 、 @app.on_event("shutdown") 是旧版本生命周期钩子；
  lifespan是官方推荐新写法，异步上下文管理器。


  1. on_event：存在缺陷，多个startup事件之间状态共享有坑；多次重复加载应用时会重复执行。

  2. lifespan：统一管理应用启动、销毁逻辑， yield 之前执行启动逻辑（初始化Redis连接池、数据库），yield之后执行关闭逻辑（关闭连接）。代码聚合在一起，更规范。

  项目中使用 lifespan ，在应用启动的时候初始化Redis连接池，服务关闭时释放资源。

  **startup里面可以写阻塞代码吗？**

  async模式下不能写阻塞代码，会卡住服务启动

- [ ] 你的项目里 FastAPI 的路由是怎么组织的？

  我没有把全部接口写在主app文件中，使用APIRouter路由分组做模块化拆分。


  1. 按业务模块拆分多个router，比如登录模块、测试用例生成模块。

  2. 每个router统一添加路由前缀 /api/v1 ，统一管理标签。

  3. 在主文件中通过 app.include_router() 把各个子路由挂载到主app上。
    好处：代码解耦，业务模块分开，项目规模变大之后方便维护。

    **APIRouter的prefix参数作用？**

    统一给该分组下全部接口加上URL前缀，不用每一个接口重复写路径。

