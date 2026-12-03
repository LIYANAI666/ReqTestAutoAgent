# ReqTestAutoAgent 代码库审计报告（2026-11-23）

> 审计性质：只读代码审计，未修改业务源码、未写入真实数据库、未调用真实付费模型。
> 审计范围：后端 `api/ services/ agents/ orchestrator/ core/ data/ integrations/ utils/ config/ migrations/`，前端 `frontend/src/`，测试、脚本、部署配置。
> 证据原则：结论均附文件路径（必要时行号）；无法证实的内容标记 UNVERIFIED；不依据 README/注释推断实现。
> 本文取代 2026-11-11 的历史快照。分阶段过程记录见 `docs/audit/PHASE_A_SCAN.md` ~ `PHASE_F_CROSS_CHAIN.md`。

---

## 1. 项目概况

ReqTestAutoAgent 是「需求驱动 + 思维导图确认 + 规则规划 + 分批生成」的测试设计平台。当前代码同时存在**两代实现**：

- 线性实现：`services/workflow_service.py` 直接调用 LLM，串联 上传 → 测试点 → 脑图 → 版本 → 用例。
- LangGraph 实现：`orchestrator/graph/*` 以 10 节点图实现「脑图确认后生成用例」，带 SQLite checkpoint 与人工中断。

两代实现都可用，但产出落在不同的用例表，前端主要维护旧表，形成核心业务断链（见第 9 节）。

实际形态为**扁平单仓**（FastAPI + 同仓 Vue3），不存在 `PROJECT_STRUCTURE.md` 声称的 `backend/` 目录。

---

## 2. 技术架构实况

| 层 | 技术 | 关键事实 |
|---|---|---|
| 前端 | Vue 3 + TS + Element Plus + Pinia + Vue Router + Vite | 16 个路由页面；7 个孤儿页面；simple-mind-map 0.14 |
| 后端 | FastAPI 0.104 + SQLAlchemy + Pydantic + Alembic | 16 个 router 注册（`api/main.py#L185-L200`） |
| AI | LangChain + LangGraph 0.2.45 | 8 个 Agent + 10 节点工作流 |
| 数据 | SQLite（默认）+ 文件型向量库 | 同时存在 `reqtestagent.db`/`test_agent.db`/`graph_checkpoints.db`/`test_api.db` |
| 缓存 | Redis（可选） | 两套独立实现并存 |
| 部署 | Docker + nginx + compose（3 份） | 默认 compose 配置漂移，无法直接拉起（见第 11 节） |

---

## 3. 实际目录结构（一级）

```
api/            main.py、dependencies.py、deps.py、models.py、sse_stream.py、routes/18
services/       19 个业务服务
agents/         base/ requirement/ testcase/ bug/ change/ ui（另有 4 个空目录）
orchestrator/   main_orchestrator.py、workflow_state.py、graph/、api/routes/
core/           state_graph.py（自研）、models/（Pydantic）；repositories/schemas 为空
data/           database/schema/unit_of_work、entities/10、repositories/6、多份 db
integrations/   llm/、vector_store/（database/notification/test_platform/vector_db 为空）
utils/          document_parser/、ui_parser/、logger/captcha/validators/redis_cache 等
config/         settings.py、prompts.yaml（未使用）、logging.yaml、env/
migrations/     4 个版本脚本（单 head）
frontend/src/   api/ components/ composables/ i18n/ layouts/ router/ stores/ views/
tests/          unit 10 / api 10 / integration 2 / agents 1
scripts/ deploy/ docs/ tools/e2e/ SOURCE_EXTRACT/(376 文件副本，git 未跟踪)
```

---

## 4. 后端架构

### 4.1 入口与依赖

- lifespan 内自动执行 Alembic `upgrade head`，随后初始化向量库（失败仅 warning）（`api/main.py#L28-L63`）。
- 全局鉴权中间件只检查 `Bearer ` 前缀，不验证 token（`api/main.py#L111-L154`）。
- 依赖注入存在两套：`api/deps.py`（`get_db` 不提交）与 `api/dependencies.py`（`get_db_session` 自动提交），事务语义不一致。
- 路由普遍绕过 Service/Repository 直接操作实体（project/requirement/bug/testcases 部分/workflow_cases/mindmap_poc）。

### 4.2 API 路由

18 个路由文件中 16 个已注册；`api/routes/testcase.py` 全仓库无引用（死路由）。
`/testcases` 前缀下并存「用例库」实现与旧 CRUD；`/workflow`、`/workflow/graph`、`/workflows` 三套工作流接口并存。
完整对照见 `docs/audit/PHASE_B_BACKEND.md` 第 3 节。

### 4.3 安全

- token 为 `user_id.uuid`，无签名/无过期，`verify_token` 仅查库 → **可伪造**（`services/auth_service.py#L210-L243`、`#L319-L331`）。
- requirements / bugs / 旧 testcases / changes / ui-tests / deep-analysis 等接口缺少用户隔离。
- LLM 连接测试接受任意 `base_url` → SSRF 风险。
- 部署脚本硬编码 `admin/admin123`（`deploy/deploy_ecs.sh#L53`）。

---

## 5. 前端架构

- 正式页面 16 个，侧边栏只暴露 9 个；MindMapReview / TestVerification / WorkflowCases / Profile 只能 URL 直达。
- 孤儿页面 7 个 + 旧版 `components/MindMapEditor.vue`；构建时 unplugin 报 `MindMapEditor` 组件名冲突。
- `GenerateTest.vue`（5 条 `/generate/*` 路由）为前端本地模拟生成（`setTimeout` + 固定样例），不调用 AI。
- i18n 词典 508 key 中英齐全，但多页硬编码中文（GenerateTest 298 行、Login 237 行等），切换语言不彻底。
- Login 使用原生 `fetch`，绕过统一 `http.ts` 拦截器。
- 思维导图保存时业务树与渲染快照未分离（`MindMapView.vue#L322`）。

---

## 6. 数据库与持久化

- 默认 SQLite；Alembic 单 head：`9364 → update_user_constraints → c6a6(p5 baseline) → f1a7(llm providers)`，全新库迁移实测成功。
- `WorkflowTestCaseEntity` 已具备 V2 全部字段（`test_point_id/mindmap_version_id/generation_task_id/source_refs` 等）；旧 `TestCaseEntity` 不具备。
- 除旧用例体系（suite/execution/audit）外，**projects ↔ requirements ↔ analyses ↔ mindmaps ↔ cases 均无外键**。
- 删除项目显式保留关联需求与用例，且无级联约束 → 孤儿数据。
- `core/models`（Pydantic 领域模型）与 `data/entities`（SQLAlchemy）双模型体系并存。

---

## 7. AI Agent 架构

| 组件 | 事实 |
|---|---|
| BaseAgent | `__init__` 无 user_id；tenacity 最多 3 次重试；统一 run/日志/度量 |
| 8 个 Agent | 均使用全局 `get_llm_client()`，无法使用用户模型配置；多数 `json.loads` 直解，无 Pydantic 校验 |
| Prompt | 硬编码在 `integrations/llm/prompts.py`；`config/prompts.yaml` 全仓库零引用 |
| UI Agent | 重写 `execute` 签名并返回 dict，绕过 BaseAgent 统一框架 |
| 模型注入 | 仅 `WorkflowService._llm_for(user_id)` 生效；LangGraph 生成与 Agent 均未注入 |

目标 11 节点工作流：已实现 10 个，缺 `analyze_function_hierarchy`；`analyze_requirements` 不调用 LLM，仅做数据转换。

---

## 8. 主要业务流程（结论）

见 `docs/ARCHITECTURE_AND_CALL_CHAIN.md`。摘要：

1. 登录 → 项目 → 上传解析 → 脑图生成：连通。
2. 脑图编辑/保存/版本/回显：连通，但渲染快照失真、无离开保护。
3. 用户确认 → LangGraph 生成：连通（10 节点、interrupt/resume、校验补全、落库）。
4. 用例查询/编辑/删除：页面使用旧表，与 AI 生成的新表不通。
5. 模型配置：可保存、可测试、部分注入。

---

## 9. 核心业务断链：用例双库

```
AI 生成（线性/LangGraph） → workflow_test_cases（V2 字段齐全）
页面管理（TestCasesView）  → test_cases（旧表，无 V2 字段）
                     前端 batchCreateLibrary 复制（V2 字段丢失）
```

- 两表无外键、无映射、无服务层同步；生成结果与页面数据双写不一致。
- LangGraph 结果只能通过隐藏页 `/workflow-cases` 查看。
- 这是当前项目距离「产品闭环」最大的缺口，优先级最高。

---

## 10. 测试与部署

- 后端：193 用例，189 passed / 1 failed / 3 skipped，行覆盖率 45%；唯一失败为 Windows 临时目录 SQLite 二次迁移 I/O 错误，需 CI 复跑。
- 前端：4 个 spec（28 用例）通过；eslint 0 错误；生产构建成功（49s）。
- 覆盖不足：无 token 安全、跨用户隔离、模型注入、脑图快照、页面级测试。
- 部署：默认 compose 存在数据库驱动、LLM 环境变量名、Celery worker 三处致命漂移。

---

## 11. 功能状态分类（摘要）

完整证据见 `docs/IMPLEMENTATION_STATUS.md`。

| 状态 | 代表功能 |
|---|---|
| DONE | 登录注册、项目管理、文档上传解析、线性脑图生成/保存/版本、LangGraph 确认生成、用例库 CRUD/回收站/审计、LLM 配置 CRUD、Alembic 迁移 |
| PARTIAL | 模型注入、脑图业务树/渲染快照分离、i18n 落地、用例执行结果、需求/BUG 隔离 |
| UI_ONLY | GuideView；Thinking 展示类组件 |
| MOCK | GenerateTest（本地模拟生成并落库） |
| NOT_CONNECTED | 需求/BUG/变更/UI 测试/深度分析接口；旧编排器 `/workflows`；Agent 模型配置；`api/routes/testcase.py` |
| NOT_IMPLEMENTED | `analyze_function_hierarchy`；独立需求事实抽取；用例版本管理；异步任务（Celery） |
| UNVERIFIED | 真实付费模型联调；E2E UI smoke；跨用户主动登出清理；生产容器运行状态 |

---

## 12. 主要风险

1. 鉴权可伪造（P0）。
2. 多接口无用户隔离（P0）。
3. 用例双库断链（P0/P1）。
4. 模型配置对 Agent/LangGraph 无效（P1）。
5. 部署配置不可直接运行（P1）。
6. 三套工作流/两套缓存/双模型体系造成维护成本（P2）。
7. 测试未覆盖安全与业务闭环（P2）。

---

## 13. 审计方法与限制

- 方法：静态阅读（分段/全文）+ 全仓 import/调用扫描 + 真实执行 pytest/vitest/eslint/build/alembic。
- 限制：未启动浏览器做 UI 实测（`tools/e2e/ui_smoke.py` 未执行）；未配置真实 LLM Key，AI 输出质量未验证；Windows 环境下 1 个迁移测试失败尚未在 CI 复现。
