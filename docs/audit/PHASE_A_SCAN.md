# 阶段 A：项目整体扫描与目录梳理（只读审计）

> 审计时间：2026-11-23
> 审计方式：静态源码读取 + 目录/导入关系扫描，未修改任何业务代码，未写入真实数据库，未调用真实付费模型。
> 结论口径：只有能被源码证明的内容才写入；无法证明的标记 UNVERIFIED。

---

## 1. 仓库根目录实况

```
ReqTestAutoAgent/
├── api/                     FastAPI 入口与路由层
│   ├── main.py              应用入口（16 个 router 注册、CORS、鉴权中间件、SPA 托管）
│   ├── dependencies.py      Bearer Token -> user_id 依赖
│   ├── deps.py              DB 会话 / Service 工厂 / UoW 依赖
│   ├── models.py            API 请求/响应 Pydantic 模型
│   ├── sse_stream.py        SSE 流式推送
│   └── routes/              18 个路由文件（见 §4）
├── services/                业务服务层（19 个模块）
├── agents/                  AI Agent 层
│   ├── base/                BaseAgent / AgentResult
│   ├── requirement/         requirement_parser_agent, deep_analyzer_agent
│   ├── testcase/            test_generator_agent, comprehensive_test_generator
│   ├── bug/                 bug_correlator_agent
│   ├── change/              change_detection_agent
│   ├── ui/                  ui_test_generator_agent
│   └── bug_correlator/ requirement_parser/ test_generator/   ← 空目录（历史遗留）
├── orchestrator/            编排层（两套实现）
│   ├── main_orchestrator.py 旧版主编排器（Agent 串行编排）
│   ├── workflow_state.py    旧版 WorkflowState
│   ├── graph/               LangGraph 工作流（graph.py/nodes.py/state.py/service.py）
│   └── api/routes/workflow.py  /api/v1/workflows/* 编排接口
├── core/
│   ├── state_graph.py       自研 StateGraph（不依赖 langgraph，仅单测引用）
│   ├── models/              Pydantic 业务领域模型（requirement/testcase/bug/project/ui_test/deep_analysis）
│   ├── repositories/        空目录
│   ├── schemas/             空目录
│   └── services/            仅 __init__.py
├── data/
│   ├── database.py          SQLAlchemy Engine/Session 单例、safe_commit、session_scope
│   ├── schema.py            Alembic upgrade 入口
│   ├── unit_of_work.py      UnitOfWork / RepositoryFactory
│   ├── entities/            10 个 SQLAlchemy 实体
│   ├── repositories/        base + bug/project/requirement/testcase/user
│   ├── reqtestagent.db      默认 SQLite（settings.DATABASE_URL）
│   ├── test_agent.db        另一份 SQLite
│   ├── graph_checkpoints.db LangGraph checkpoint 库
│   └── requirements/ testcases/ bugs/ vector_index/   文件型数据目录
├── integrations/
│   ├── llm/                 langchain_client/chains/prompts/compat
│   ├── vector_store/        base/manager/faiss_store/chroma_store/rag_enhancer
│   └── database/ notification/ test_platform/ vector_db/   ← 空目录
├── utils/                   logger/validators/captcha/file_handler/redis_cache/cache_decorator
│   ├── document_parser/     pdf/word/markdown 解析
│   └── ui_parser/           element_parser, playwright_generator
├── config/                  settings.py, prompts.yaml, logging.yaml, env/.env.dev|prod|staging
├── migrations/              4 个 version 脚本 + env.py
├── frontend/                Vue3 + TS + Element Plus + Pinia + Vite
│   ├── src/{api,components,composables,i18n,layouts,router,stores,styles,types,utils,views}
│   ├── dist/ node_modules/
├── tests/                   unit(10) / api(10) / integration(2) / agents(1) / e2e
├── tools/e2e/               ui_smoke.py + run_ui_smoke.ps1
├── scripts/                 34 个手工脚本（init/migrate/verify/调试）
├── deploy/                  12 个部署脚本与 systemd 文件
├── docs/                    31 个文档（含历史审计报告、面试题库、学习指南）
├── SOURCE_EXTRACT/          376 个文件的源码副本（git 未跟踪）← 疑似交付用快照
└── 根目录遗留脚本            test_auth_api.py / test_auth_simple.py / test_database*.py /
                             test_db_direct.py / test_comprehensive_agents.py / demo.py /
                             temp_api_test.py / check_test_users.py / query
```

其他根目录产物：`frontend-dist/`、`htmlcov/`、`.coverage`、`test_api.db(+wal/shm)`、`logs/`、`temp/`、`exports/`、`screenshots/`、`notebook/`、`ssl/`、`.dbg/`、`.pytest_cache/`、`.ruff_cache/`。

---

## 2. 核心模块职责（含源码证据）

| 模块 | 职责 | 关键证据 |
|---|---|---|
| api/main.py | 应用装配：Alembic 迁移、向量库初始化、CORS、`/api/v1/` 全局 Bearer 中间件、全局异常处理、SPA 静态托管、健康检查 | `api/main.py#L28-L63`、`L91-L154`、`L174-L200`、`L319-L329` |
| api/deps.py | DB Session、UnitOfWork、Repository、Service 工厂依赖 | `api/deps.py#L17-L60` |
| api/dependencies.py | 从 Authorization 解析 Bearer Token → user_id | `api/dependencies.py#L20-L70` |
| api/routes/testcases.py | 「用例库」主实现：CRUD、批量、回收站、审计历史、统计、Suite/Run/Execution、草稿（约 1960 行） | `api/routes/testcases.py#L37`、`L618-L1778` |
| api/routes/testcase.py | 另一套用例 CRUD + generate + export —— **未被 main.py 注册** | `api/routes/testcase.py#L25`，main.py 无引用 |
| api/routes/comprehensive_testcases.py | 多种测试类型生成入口，内部调用 `MainOrchestrator` | `L16`、`L55`、`L110-L203` |
| api/routes/workflow.py | 线性工作流：上传/分析/脑图/版本/用例生成与 CRUD | `L16`、`L65-L256` |
| api/routes/workflow_graph.py | LangGraph 人工审核工作流：start/status/confirm/cancel | `L13`、`L34-L86` |
| api/routes/workflow_cases.py | 工作流用例查询/改/删 | `L18`、`L39-L121` |
| api/routes/deep_analysis.py | 深度分析（自带上 `/api/v1/deep-analysis` 前缀，故注册时不加 prefix） | `L21`、`L69-L250` |
| api/routes/mindmap_poc.py | 脑图快照 PoC（GET/POST snapshot） | `L24`、`L80-L102` |
| api/routes/llm.py | 用户级模型配置 CRUD + 连接测试 + 供应商目录 | `L10`、`L37-L103` |
| services/workflow_service.py | 文件/文本入库→测试点→脑图→版本→用例的线性业务实现；直接调用 LLM client，不经过 agents | `services/workflow_service.py#L33`、`L245-L357`、`L629-L816` |
| services/test_planning_service.py | 测试计划与用例校验（build_test_plan / validate_cases） | 被 `orchestrator/graph/nodes.py` 引用 |
| services/test_method_engine.py | 测试设计方法引擎（等价类/边界值等） | `services/test_method_engine.py` |
| services/mind_map_service.py | 脑图提示词与结构化输出（deep_analysis 链路） | `services/mind_map_service.py` |
| services/testcase_service.py | 旧版 Agent 驱动用例生成与持久化 | 引用 `agents.testcase.test_generator_agent` |
| services/testcase_draft_service.py | 用例草稿存取 | 被 `api/routes/testcases.py` 多次引用 |
| services/llm_provider_service.py | 用户模型配置存储/加密/连通性 | `services/llm_provider_service.py` |
| services/llm_config_resolver.py | 用户配置 → LLM 连接参数解析 | `services/llm_config_resolver.py` |
| services/iteration_service.py | 深度分析迭代反馈闭环 | 引用 `agents.requirement.deep_analyzer_agent` |
| services/verification_service.py | 4 轮自检与报告（41KB，最大服务） | `services/verification_service.py` |
| orchestrator/graph/* | LangGraph 目标工作流：10 个节点 + TypedDict State + checkpointer service | `orchestrator/graph/graph.py#L68-L95`、`state.py#L9-L57` |
| orchestrator/main_orchestrator.py | 旧编排器：Agent 串行 + 直接写 data 实体 | `orchestrator/main_orchestrator.py` |
| core/state_graph.py | 自研 StateGraph（docstring 明确「不依赖 langgraph」） | `core/state_graph.py#L55-L72` |
| agents/base/base_agent.py | Agent 基类：LLM 调用、Prompt、JSON 解析、重试骨架 | `agents/base/base_agent.py` |
| integrations/llm/langchain_client.py | LangChain ChatModel 工厂 + 用户配置注入 | 末尾引用 `services.llm_config_resolver` |
| data/database.py | 单例 Engine、SQLite WAL、safe_commit、session_scope | `data/database.py#L50-L156`、`L259-L301` |

---

## 3. 模块依赖关系（源码可证）

### 3.1 后端分层依赖（正常方向）

```
api/routes/*  ──►  api/deps.py | api/dependencies.py
                     └──► services/*  ──► agents/*            （requirement/testcase/bug/change/iteration）
                                      ──► integrations/llm
                                      ──► integrations/vector_store
                                      ──► data/repositories ──► data/entities ──► data/database(Base)
orchestrator/graph/nodes.py ──► services/workflow_service + services/test_planning_service
                            ──► integrations/llm + data/entities（直接用 session_scope）
orchestrator/main_orchestrator.py ──► agents/* + data 实体（绕过 repositories）
```

### 3.2 已确认的异常依赖（分层/循环风险）

| 异常 | 证据 | 影响 |
|---|---|---|
| integrations → services 反向依赖 | `integrations/llm/langchain_client.py` 引用 `services.llm_config_resolver` | 集成层倒挂业务层，易循环导入 |
| agent → services 反向依赖 | `agents/change/change_detection_agent.py` 引用 `services` | Service→Agent→Service 循环风险 |
| `data/entities/testcase_entity.py` 依赖 `core/models/base` 枚举 | 实体层依赖 Pydantic 模型层 | 数据层与领域层耦合 |
| 路由直接操作 ORM/Entity | `api/routes/testcases.py`、`project.py`、`requirement.py`、`bug.py` 直接 `data.entities` + `safe_commit` | Service/Repository 被绕过，事务与隔离逻辑分散 |
| 三处直接 `session_scope` 写库 | `orchestrator/graph/nodes.py`、`workflow_service.py`、`workflow_cases.py` | 业务落库路径不统一 |

### 3.3 前端 → 后端 API 调用映射（已用 import 统计验证）

| 前端 api 模块 | 实际调用方 | 后端路由 |
|---|---|---|
| auth.ts | Login / Profile / SettingsView / http 拦截器 | /api/v1/auth/* |
| project.ts | DashboardView / ProjectListView / NewProjectView / TestCasesView | /api/v1/projects* |
| testcase.ts | DashboardView / GenerateTest / TestCasesView / TestCases / TestCaseDetail / TestRuns / Suites / Dashboard | /api/v1/testcases*（含 library/suites/runs） |
| workflow.ts | AnalysisView / MindMapView / NewProjectView / TestCasesView / RequirementWorkflow | /api/v1/workflow/* |
| workflowGraph.ts | MindMapReview | /api/v1/workflow/graph/* |
| workflowCases.ts | WorkflowCases | /api/v1/workflow/cases* |
| llm.ts | ProviderView / DashboardView | /api/v1/llm/providers* |
| system.ts | DashboardView / SettingsView | /health（非 baseURL） |
| mindmapPoc.ts | MindMapPoc（孤儿页） | /api/v1/mindmaps/poc/* |
| requirement.ts | Requirements（孤儿页） | /api/v1/requirements*、/ui-tests/generate、/testcases/generate |
| deepAnalysis.ts | 仅被 `components/MindMapEditor.vue` 引用类型（孤儿链路） | /api/v1/deep-analysis/* |

### 3.4 后端存在但当前前端未调用（阶段 A 初步结论）

- `/api/v1/bugs/*`（bug.py）—— 前端无调用
- `/api/v1/changes/*`（change.py）—— 前端无调用
- `/api/v1/ui-tests/*`、`/api/v1/testcases/generate`（comprehensive）—— 仅孤儿页 requirement.ts 引用
- `/api/v1/workflows/*`（orchestrator/api/routes/workflow.py）—— 前端无调用
- `/api/v1/deep-analysis/*` —— 仅孤儿链路
- `/api/v1/requirements/*` —— 仅孤儿页 Requirements.vue
- `/api/v1/testcases` 旧 CRUD（testcase.py）—— **路由未注册，完全不可达**

> 说明：以上为静态 import/调用扫描结论，阶段 D 会逐页核对运行时调用。

---

## 4. 路由注册现状（16 个 router）

main.py 注册顺序：`auth, requirement, testcases, project, bug, change, ui_test, comprehensive_testcases, workflows(orchestrator), deep-analysis, verification, workflow(linear), mindmaps/poc, workflow/graph, workflow/cases, llm`。

重点问题（阶段 A 记录，阶段 B 核实）：

1. **`api/routes/testcase.py` 全仓库无任何 import/注册**（已 grep 验证），是死路由文件；其内部 `/testcases/generate`、`/{test_id}` CRUD 均不可达。
2. **同前缀多实现**：`testcases.py`（用例库）与 `testcase.py`（未注册）实现同类业务，API 结构不一致。
3. **路径前缀混用**：部分 router 自带 `/api/v1/...` 前缀（deep_analysis、mindmap_poc、workflow_graph、workflow_cases、api/routes/workflow.py），注册时不再加前缀；若后续统一加 prefix 会产生 `/api/v1/api/v1/...` 双前缀。
4. **两套工作流接口并存**：`/api/v1/workflow/*`（线性）与 `/api/v1/workflow/graph/*`（LangGraph）与 `/api/v1/workflows/*`（旧编排器），职责边界需阶段 C 判定。

---

## 5. 前端页面实况

### 5.1 路由内正式页面（routes.ts）

Login、DashboardView、ProjectListView、NewProjectView、AnalysisView、MindMapView、TestCasesView、ProviderView、GuideView、SettingsView、GenerateTest（5 条旧 `/generate/*` 直达路径）、TestCaseDetail、Profile、TestVerification、MindMapReview、WorkflowCases。

### 5.2 孤儿页面（0 处引用，无路由入口）

| 文件 | 说明 |
|---|---|
| views/Dashboard.vue (26KB) | 与 DashboardView.vue 重复 |
| views/TestCases.vue (37KB) | 与 TestCasesView.vue (40KB) 重复 |
| views/Requirements.vue | 旧需求页 |
| views/RequirementWorkflow.vue (15KB) | 旧脑图工作流页，唯一使用者是旧 `components/MindMapEditor.vue` |
| views/Suites.vue / TestRuns.vue | 旧套件/执行页 |
| views/MindMapPoc.vue | PoC 页（`/mindmap-poc` 已 redirect 到 `/mindmap`） |
| components/MindMapEditor.vue (19KB) | 旧版编辑器（import deepAnalysis 类型），仅被孤儿页引用 |

结论：**思维导图正式链路是 `components/mind-map/MindMapEditor.vue`（simple-mind-map 0.14，已安装）+ mindMapAdapter.ts + types.ts**，被 MindMapView / MindMapReview / MindMapPoc 使用；旧版 `components/MindMapEditor.vue` 属于历史资产。

---

## 6. 重复实现 / 历史遗留清单（阶段 A 判定）

| # | 类别 | 对象 | 判定 |
|---|---|---|---|
| 1 | 工作流 | `orchestrator/main_orchestrator.py` + `workflow_state.py` vs `orchestrator/graph/*` vs `core/state_graph.py` | 三套并存；`core/state_graph.py` 仅单测使用，生产不可达 |
| 2 | 路由 | `api/routes/testcase.py` vs `testcases.py` | testcase.py 未注册（死代码） |
| 3 | 脑图 | `services/mind_map_service.py`（deep_analysis） vs `services/workflow_service.py` 内 `_build_mindmap_from_llm` | 两套脑图生成/规范化逻辑 |
| 4 | 用例生成 | `services/testcase_service.py`(Agent) vs `services/workflow_service.generate_testcases` vs `orchestrator/graph` P4 节点 | 三条生成链路 |
| 5 | 缓存 | `services/redis_cache.py`(RedisCacheService) vs `utils/redis_cache.py`(RedisCache) | 两个独立 Redis 单例实现 |
| 6 | 模型层 | `core/models/*`（Pydantic） vs `data/entities/*`（SQLAlchemy） | 双模型体系；`core/repositories`、`core/schemas` 为空目录 |
| 7 | 数据库 | `data/reqtestagent.db`、`data/test_agent.db`、`data/graph_checkpoints.db`、根 `test_api.db` | 多库并存，默认库由 settings 决定 |
| 8 | 前端页面 | Dashboard/TestCases 各两版；MindMap 三个页面 + 两个编辑器 | 见 §5.2 |
| 9 | 空目录 | `api/v1`、`core/repositories`、`core/schemas`、`core/services`、`agents/{bug_correlator,requirement_parser,test_generator,test_generator/test_methods}`、`integrations/{database,notification,test_platform,vector_db}` | 目录结构承诺 ≠ 实际实现 |
| 10 | 源码副本 | `SOURCE_EXTRACT/`（376 files，git untracked） | 与主源码重复，易失真 |
| 11 | 根目录脚本 | `test_*.py` ×6、`demo.py`、`temp_api_test.py`、`check_test_users.py`、`query` | 非 pytest 正式测试，临时脚本 |
| 12 | 文档 | `docs/CODEBASE_AUDIT.md`、`REFACTOR_GAP_ANALYSIS.md`（2026-11-14） | 历史审计报告，需与本轮结论对齐 |

---

## 7. 文档与源码冲突（记录，按「源码为准」）

| 文档 | 文档主张 | 源码事实 |
|---|---|---|
| PROJECT_STRUCTURE.md | 存在 `backend/` 目录，agents 下含 `orchestrator/` | 无 `backend/`；orchestrator 为根级独立包 `orchestrator/` |
| PROJECT_STRUCTURE.md | `utils/redis_cache.py` 为唯一缓存 | `services/redis_cache.py` 另有一套 |
| 历史 CODEBASE_AUDIT.md | 见 docs 原文 | 未在本轮复核，阶段 A 不作为证据 |

---

## 8. 阶段 A 未覆盖 / 待后续阶段

- 各路由内部业务逻辑、鉴权与用户隔离实现细节 → 阶段 B
- `orchestrator/graph/nodes.py` 10 个节点真实实现与持久化 → 阶段 C
- LLM 配置是否真正注入 Agent（`llm_config_resolver` 调用链） → 阶段 C/E
- 实体/迁移一致性、mindmap 版本 vs 用例字段 → 阶段 B/F
- 前端页面运行时行为、Mock 数据、i18n 完整性 → 阶段 D
- 测试执行结果、部署可用性 → 阶段 E

---

## 9. 阶段 A 结论摘要

1. 项目实际是**扁平单仓**：FastAPI 后端（api/services/agents/orchestrator/core/data/integrations/utils）+ 同仓 frontend，而非结构文档描述的 backend/ 分层。
2. 存在**三套工作流、两套用例 CRUD、两套缓存、双模型体系**；V2 目标链路的骨架已存在于 `orchestrator/graph`（10 节点，缺 `analyze_function_hierarchy` 节点）。
3. 前端正式导航只有 16 个路由页面，存在 7 个孤儿页面与 1 个旧版脑图编辑器，旧链路依赖 `deepAnalysis.ts`。
4. 至少 6 组后端接口当前无前端调用，`api/routes/testcase.py` 完全未注册。
5. 多数据库文件并存，数据库口径需在阶段 B 确认（默认 SQLite，迁移走 Alembic）。
