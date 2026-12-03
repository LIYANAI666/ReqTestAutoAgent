# 阶段 B：后端 API / Services / 数据库访问审计（只读）

> 审计时间：2026-11-23
> 范围：api 入口与依赖、api/routes 全部 18 个文件、services 核心服务、data 实体字段与事务方式。
> 说明：本阶段只读；未调用真实付费模型；未写入真实数据库。结论均附源码位置。

---

## 1. 应用入口与依赖注入

| 项目 | 事实 | 证据 |
|---|---|---|
| 应用装配 | lifespan 内执行 Alembic `upgrade_database()`，再做向量库初始化（失败仅 warning） | `api/main.py#L28-L63` |
| Router 注册 | 16 个 router；`api/routes/testcase.py` 未注册 | `api/main.py#L15-L23`、`L185-L200` |
| CORS | 硬编码 localhost + 生产 IP/域名白名单 | `api/main.py#L91-L108` |
| 全局鉴权中间件 | **只检查是否携带 `Bearer ` 前缀，不验证 token 有效性** | `api/main.py#L111-L154` |
| 全局异常 | 统一 500，`detail` 仅在 `app.debug` 时返回 | `api/main.py#L157-L171` |
| SPA 托管 | `/assets` 静态挂载 + 兜底 `/{full_path}` 返回 index.html | `api/main.py#L174-L180`、`L319-L329` |
| 依赖注入 A | `api/deps.py`：`get_db`（**不 commit**）、Repo/Service 工厂、分页 | `api/deps.py#L17-L60`、`L132-L169` |
| 依赖注入 B | `api/dependencies.py`：`get_current_user_id`（每次新建 session 校验）、`get_db_session`（**自动 commit**） | `api/dependencies.py#L20-L95`、`L148-L167` |
| 双依赖模块 | 两套 DB 依赖语义不同；路由混用，事务边界不一致 | 同上 |
| SSE | `SSEStreamManager` 以内存 dict 保存 asyncio.Queue | `api/sse_stream.py#L52-L70` |

结论：入口层可用，但存在「中间件假鉴权 + 双依赖模块 + 事务语义不一致」三项结构性问题。

---

## 2. 鉴权与 token 机制（P0 级问题）

### 2.1 Token 无签名、无过期校验

| 事实 | 证据 |
|---|---|
| 生成方式：`f"{user_id}.{uuid4().hex}"`（无签名、无时间戳） | `services/auth_service.py#L319-L331` |
| 校验方式：按 `.` 切分取 `parts[0]` 当 user_id 查库，只要用户存在且 active 即通过 | `services/auth_service.py#L210-L243` |
| 不存在 JWT/签名/过期时间校验；`ACCESS_TOKEN_EXPIRE_MINUTES` 未参与校验 | 同上 |
| 缓存命中直接返回用户信息（key 为 token 原文） | `services/auth_service.py#L221-L225` |

**影响**：任何请求伪造 `Authorization: Bearer <任意已存在user_id>.x` 即可通过鉴权，等同越权登录。属最高优先级安全问题。

### 2.2 绕过 AuthService 的独立 token 解析

`api/routes/workflow.py#L19-L25` 自行实现 `get_user_id()`：直接 `token.split(".")[0]`，无任何校验，且在无 token 时默认返回 `"anonymous"`。该 router 的 13 个接口全部使用它（`/api/v1/workflow/*`），因此该链路既无鉴权、也可把数据写到 `anonymous` 名下。

---

## 3. API 对照表（鉴权 / 隔离 / 落点）

| 路由文件 | 前缀 | 鉴权依赖 | 用户隔离 | 数据落点 | 前端调用 |
|---|---|---|---|---|---|
| auth.py | /auth | 公开 + /me 系列 | 按 token | AuthService→UserRepository | 有 |
| project.py | /projects | ✓ 全部 | ✓ `find_by_user` | ProjectRepository + 直写 Entity | 有 |
| testcases.py（用例库部分） | /testcases | ✓ 基本全覆盖 | ✓ `user_id` 过滤 | Repository/Entity + safe_commit | 有 |
| testcases.py（底部旧接口） | /testcases | ✗ 无 | ✗ 全局 | Repository | 间接（`testcase.ts` 旧方法） |
| testcases.py `/stats`、`/suites` GET | /testcases | ✗ 无 | ✗ 全局 | Repository | 有（TestCasesView/旧页） |
| comprehensive_testcases.py | /testcases | ✗ 无 | ✗ 无 user_id | 仅内存返回，不落库 | 仅孤儿页 |
| requirement.py 创建 | /requirements | ✓ | ✓ 写入 user_id | 直写 Entity + safe_commit | 仅孤儿页 |
| requirement.py 其它 5 个 | /requirements | ✗ | ✗ 无 user_id 过滤 | 直写 Entity | 仅孤儿页 |
| bug.py 创建 | /bugs | ✓ | ✓ | 直写 Entity | ✗ 无调用 |
| bug.py 其它 6 个 | /bugs | ✗ | ✗ 全局 | 直写 Entity；correlate 内部自建 session | ✗ 无调用 |
| change.py | /changes | ✗ 全部 | ✗ 无 | ChangeDetectionService→DB | ✗ 无调用 |
| ui_test.py | /ui-tests | ✗ 全部 | ✗ 全局取需求 | UITestGeneratorAgent，不落库 | 仅孤儿页 |
| deep_analysis.py | /api/v1/deep-analysis | ✗ 全部 | ✗ 全局 | IterationManager（内存 + 部分实体） | 仅孤儿链路 |
| workflow.py（线性） | /api/v1/workflow | 「伪用户」 | 依赖 services 内部 user_id 过滤 | WorkflowService→workflow/mindmap 实体 | 有（5 页） |
| workflow_graph.py | /api/v1/workflow/graph | ✓ | **无任务所有权校验** | LangGraph checkpointer + 实体 | 有（MindMapReview） |
| workflow_cases.py | /api/v1/workflow/cases | ✓ | ✓ `filter_by(user_id=...)` | 直写 Entity（session_scope） | 有（WorkflowCases） |
| mindmap_poc.py | /api/v1/mindmaps/poc | ✓ | ✓ | MindMapVersionEntity，乐观锁 | 有（PoC 页） |
| verification.py | /verification | ✓ | ✓ 传 user_id | VerificationService | 有（TestVerification） |
| llm.py | /llm | ✓ 全部 | ✓ 所有查询带 user_id | LLMProviderService→session_scope | 有（ProviderView） |
| testcase.py | /testcases | ✗ | ✗ | — | **未注册，不可达** |

### 已确认的越权/泄露点（IDOR）

1. `GET /api/v1/requirements/`、`/{id}`、`PUT`、`DELETE` 无 user_id 过滤（`api/routes/requirement.py#L152-L280`）。
2. `GET /api/v1/bugs/`、`/{id}`、`resolve`、`close`、`DELETE` 无 user_id 过滤（`api/routes/bug.py#L196-L315`）。
3. `GET /api/v1/testcases/`、`/{case_id}` 无鉴权、无 user_id 过滤，返回全库用例（`api/routes/testcases.py#L1778-L1820`）。
4. `GET /api/v1/testcases/stats`、`/suites` 无鉴权、全局统计（`api/routes/testcases.py#L290-L323`）。
5. `workflow_graph` 的查询/确认/取消只校验任务存在，不校验 `state["user_id"] == 当前用户`（`api/routes/workflow_graph.py#L50-L93` + `orchestrator/graph/service.py#L54-L115`）。
6. `change.py`、`ui_test.py`、`deep_analysis.py`、`comprehensive_testcases.py` 全部接口无用户身份依赖。

> 说明：以上接口目前多数前端未调用，但服务已暴露在 `/api/v1` 下，中间件只做「有 Bearer 即放行」，风险真实存在。

---

## 4. Services 审计

| Service | 职责 | 数据访问 | 事务 | 关键结论 / 问题 |
|---|---|---|---|---|
| auth_service.py | 登录/注册校验/token 校验/改密 | UserRepository | 显式 commit | token 无签名（P0）；登录失败也写日志 |
| requirement_service.py | 文档解析 + LLM 需求结构化 | Agent + 直连 DB/向量库 | 内部处理 | 被路由以单例复用；无 user 维度 |
| testcase_service.py | Agent 生成用例并落库 | TestGeneratorAgent + DB | 内部处理 | 旧链路，与 workflow/testcases 并行 |
| testcase_draft_service.py | 草稿 CRUD | 直写 TestCaseDraftEntity | safe_commit | 与 `/testcases/drafts` 绑定，隔离 ✓ |
| test_planning_service.py | 计划 + 校验（**纯规则，不调 LLM**） | 无 | 无 | 6 方法 base_count + P0/P1 +1，可审计；覆盖/重复/字段/来源 6 项校验 |
| test_method_engine.py | 测试方法引擎 | LLM client | 无 | 在 deep_analysis/iteration 链路，与 P4 规则引擎重复职责 |
| mind_map_service.py | 脑图提示词 + 结构化输出 | LLM client | 无 | 与 workflow_service 内脑图构建重复 |
| workflow_service.py | 线性工作流全部业务 | workflow/mindmap 实体 + session_scope | 每方法独立事务 | 按 user_id 取模型配置（`_llm_for`）；文件/文本→测试点→脑图→版本→用例 |
| iteration_service.py | 深度分析迭代闭环 | DeepAnalysisEntity 等 + Agent | 内部处理 | deep_analysis 路由依赖，用户维度缺失 |
| verification_service.py | 4 轮自检 | 直写用户/用例实体 | safe_commit | 测试用途服务进入生产路由 |
| llm_provider_service.py | 模型配置 CRUD/加密/连接测试 | LLMProviderConfigEntity | session_scope | Fernet 加密 + 掩码 ✓；`_probe` 对任意 base_url 发请求（SSRF 风险） |
| llm_config_resolver.py | 解析用户默认启用配置 | LLMProviderConfigEntity | session_scope | 无默认配置返回 None → 回退全局 .env ✓ |
| redis_cache.py | Redis 单例封装 | — | — | 与 `utils/redis_cache.py` 重复实现 |

### 4.1 模型配置是否注入 Agent（阶段 B 已可判定）

- `integrations/llm/langchain_client.py#L424-L465`：`get_llm_client(user_id)` 会调用 `resolve_user_llm_settings(user_id)`，命中则用用户配置构建 ChatModel，未命中回退全局。**能力存在**。
- `services/workflow_service.py#L40-L42`：`_llm_for(user_id)` 正确传递 user_id。**线性链路已注入**。
- `orchestrator/graph/nodes.py#L341`：`generate_cases_via_llm` 调用 `get_llm_client()` **未传 user_id** → LangGraph 用例生成使用全局模型，而非用户配置。**注入不完整**。
- `agents/base/base_agent.py`：Agent 初始化未接收 user_id（`__init__` 无 user 参数），Agent 链路无法使用用户模型配置。

### 4.2 事务与隔离

- 三种事务口径并存：`get_db`（不提交，路由内 `safe_commit`）、`get_db_session`（依赖退出时提交）、`session_scope`（服务内自动提交）。
- 路由直写实体：project / requirement / bug / testcases(部分) / workflow_cases / mindmap_poc，Repository 层被绕过。
- 删除：`testcases.py` 采用软删除 + 回收站 + 审计，属于当前最完整实现；requirement/bug 为直接删除，无级联清理。

---

## 5. 数据库字段与目标架构差距

| 目标字段 | TestCaseEntity（旧） | WorkflowTestCaseEntity（V2） |
|---|---|---|
| 测试用例编号 | test_id ✓ | case_no ✓ |
| 主功能 / 子功能 | ✗ | main_function / sub_function ✓ |
| 优先级 / 标题 / 前置 / 步骤 / 预期 / 结果 | 部分 ✓（无 main/sub） | 全部 ✓（test_result 默认「未执行」） |
| test_point_id | ✗ | ✓ |
| mindmap_version_id | ✗ | ✓ |
| generation_task_id | ✗ | ✓ |
| source_refs | ✗ | ✓ |
| user_id / project_id | ✓ / ✓（project 可空） | ✓ / ✗（无 project_id） |

证据：`data/entities/testcase_entity.py#L21-L122`，`data/entities/workflow_entity.py#L82-L112`。
结论：**V2 所需字段只在 workflow 实体中存在**；旧用例库实体与目标模型不兼容，两套用例数据无法直接合并。

---

## 6. 前后端断链（阶段 B 复核）

- 前端零调用：`/bugs`、`/changes`、`/workflows`（旧编排器）、`/deep-analysis`、`/ui-tests`、`/requirements`。
- 前端调用但实现为「内存/规则」：`/testcases/generate`（comprehensive，仅返回、不落库）。
- 前端 `testcase.ts` 仍保留旧方法（`get('/testcases')`、`get('/testcases/{id}')`），命中无鉴权/无隔离的旧接口。

---

## 7. 阶段 B 问题清单（按严重度）

| 级别 | 问题 | 证据 |
|---|---|---|
| P0 | Token 可伪造（无签名/无过期） | auth_service.py#L210-L243, L319-L331 |
| P0 | workflow.py 自解析 token 且匿名兜底 | api/routes/workflow.py#L19-L25 |
| P0 | 用例/需求/BUG 列表接口无用户隔离 | testcases.py#L1778, requirement.py#L152, bug.py#L196 |
| P1 | LangGraph 用例生成未使用用户模型配置 | orchestrator/graph/nodes.py#L341 |
| P1 | Agent 基类无 user 维度，模型配置无法覆盖 Agent | agents/base/base_agent.py#L134-L160 |
| P1 | LangGraph 任务查询/确认无所有权校验 | workflow_graph.py#L50-L93 |
| P1 | 连接测试接口可请求任意 base_url（SSRF） | llm_provider_service.py#L268-L299 |
| P1 | 旧用例实体缺 V2 字段，双用例模型并存 | testcase_entity.py vs workflow_entity.py |
| P2 | 双依赖模块、事务语义不一致 | deps.py vs dependencies.py |
| P2 | 两套 Redis、两套脑图、三套用例生成链路 | 见阶段 A |
| P2 | comprehensive/ui_test/deep_analysis 生成结果不落库 | 对应路由源码 |

---

## 8. 阶段 B 未完成项（转阶段 C/D）

- `agents/*` 内部 prompt、JSON 解析失败率、重试策略（阶段 C）
- `orchestrator/graph/nodes.py` 10 节点逐节点输入输出与持久化（阶段 C）
- 前端页面实际运行时行为与 i18n（阶段 D）
- Alembic 迁移覆盖与实体一致性实测（阶段 F）
