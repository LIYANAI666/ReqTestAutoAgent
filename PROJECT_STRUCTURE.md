# ReqTestAutoAgent 项目结构说明

> **本文档由源码实测生成，不是设计意图。**
> 最后核对：2026-12-03 · 核对方式：`python scripts/gen_project_facts.py`
> 结构树与统计数字来自 `<!-- BEGIN GENERATED -->` 区块，由脚本自动刷新，**请勿手改数字**。
> 若与本文件不符，以源码为准，并运行 `python scripts/gen_project_facts.py --write` 修正。

## 一、真实目录结构

这是一个**扁平单仓**：FastAPI 后端直接位于仓库根目录，前端在 `frontend/` 子目录。
不存在 `backend/` 分层目录（旧版本文档曾如此描述，已作废）。<!-- drift-ignore -->

```text
<!-- BEGIN GENERATED:tree -->
ReqTestAutoAgent/
├── api/
│   ├── routes/
│   ├── v1/
│   ├── README.md
│   ├── __init__.py
│   ├── dependencies.py
│   ├── deps.py
│   └── …(+3 个文件)
├── services/
│   ├── README.md
│   ├── __init__.py
│   ├── audit_service.py
│   ├── auth_service.py
│   └── …(+20 个文件)
├── data/
│   ├── bugs/
│   ├── entities/
│   ├── repositories/
│   ├── requirements/
│   ├── testcases/
│   ├── vector_index/
│   ├── README.md
│   ├── __init__.py
│   ├── database.py
│   ├── schema.py
│   └── …(+1 个文件)
├── orchestrator/
│   ├── api/
│   ├── graph/
│   └── __init__.py
├── agents/
│   ├── base/
│   ├── bug/
│   ├── bug_correlator/
│   ├── change/
│   ├── requirement/
│   ├── requirement_parser/
│   ├── test_generator/
│   ├── testcase/
│   ├── ui/
│   ├── README.md
│   ├── __init__.py
│   └── example_agent.py
├── integrations/
│   ├── database/
│   ├── llm/
│   ├── notification/
│   ├── test_platform/
│   ├── vector_db/
│   ├── vector_store/
│   ├── README.md
│   └── __init__.py
├── core/
│   ├── models/
│   ├── repositories/
│   ├── schemas/
│   ├── services/
│   └── __init__.py
├── config/
│   ├── env/
│   ├── README.md
│   ├── __init__.py
│   ├── logging.yaml
│   ├── prompts.yaml
│   └── …(+1 个文件)
├── utils/
│   ├── document_parser/
│   ├── ui_parser/
│   ├── README.md
│   ├── __init__.py
│   ├── cache_decorator.py
│   ├── captcha.py
│   └── …(+6 个文件)
├── migrations/
│   ├── versions/
│   ├── README
│   ├── env.py
│   └── script.py.mako
├── tests/
│   ├── agents/
│   ├── api/
│   ├── e2e/
│   ├── integration/
│   ├── unit/
│   └── __init__.py
├── tools/
│   └── e2e/
├── deploy/
│   ├── _check.py
│   ├── _check_deploy.py
│   ├── _fix_cache.py
│   ├── api_test.py
│   └── …(+8 个文件)
├── scripts/
│   ├── check_doc_drift.py
│   ├── check_pw2.py
│   ├── check_user.py
│   ├── ci_check.ps1
│   └── …(+39 个文件)
└── frontend/
    ├── e2e/
    ├── src/
    ├── README.md
    ├── eslint.config.js
    ├── index.html
    ├── playwright.config.ts
    └── …(+2 个文件)
<!-- END GENERATED:tree -->
```

## 二、事实统计

数值口径见下表第三列，全部由脚本统计。测试数据为实测执行结果，非估算。

<!-- BEGIN GENERATED:facts -->
| 指标 | 实测值 | 口径 |
|---|---|---|
| Python 模块数 | 216 | 排除 .venv / node_modules / __pycache__ |
| API 路由模块 | 10 | `api/routes/*.py` |
| API 端点数 | 107 | `@router.get/post/put/delete/patch` |
| 数据表数量 | 24 | `data/entities/*.py` 的 `__tablename__` |
| Alembic 迁移版本 | 8 | `migrations/versions/*.py` |
| LangGraph 节点数 | 11 | `orchestrator/graph/graph.py` 的 `add_node` |
| 前端页面组件 | 14 | `frontend/src/views/*.vue` |
| 前端路由条目 | 14 | `routes.ts` 中带 component 的项 |
| 后端测试文件 | 39 | `tests/**/*.py` |
| 后端测试函数 | 271 | `def test_*` 计数 |
<!-- END GENERATED:facts -->

当前后端测试基线：**276 passed / 1 skipped**（Python 3.10.11，`.venv310`，耗时约 99 秒）。
覆盖率下限由 `pytest.ini` 的 `--cov-fail-under=45` 锁定。

## 三、模块职责

| 目录 | 职责 | 关键文件（仓库相对路径） |
|---|---|---|
| `api/` | HTTP 接口层：路由注册、请求/响应模型、鉴权中间件、SSE | `api/main.py`（应用入口）、`api/models.py`（Pydantic 契约）、`api/deps.py`、`api/sse_stream.py` |
| `api/routes/` | 10 个业务路由模块，共 107 个端点 | `api/routes/testcases.py`（37）、`api/routes/auth.py`（16）、`api/routes/workflow.py`（13）、`api/routes/llm.py`（9）、`api/routes/bug.py`（7）、`api/routes/project.py`（6）、`api/routes/requirement.py`（6）、`api/routes/verification.py`（5）、`api/routes/workflow_cases.py`（4）、`api/routes/workflow_graph.py`（4） |
| `services/` | 业务逻辑层，24 个服务 | `services/test_planning_service.py`（规则式用例规划）、`services/workflow_service.py`（脑图/测试点）、`services/testcase_service.py`、`services/llm_config_resolver.py`（模型优先级）、`services/test_run_service.py`（执行批次与 JUnit 导入） |
| `data/` | 数据访问层 | `data/database.py`（引擎/Session）、`data/schema.py`（启动时迁移）、`data/entities/`（24 张表的 ORM）、`data/repositories/`、`data/unit_of_work.py` |
| `orchestrator/graph/` | LangGraph 工作流 | `orchestrator/graph/graph.py`（11 节点建图）、`orchestrator/graph/nodes.py`（节点实现）、`orchestrator/graph/service.py`（运行/中断/恢复）、`orchestrator/graph/state.py`（状态定义） |
| `agents/` | AI Agent 实现（8 个） | `agents/base/base_agent.py`（基类，重试/缓存/结构化输出）、`agents/requirement/`、`agents/testcase/`、`agents/bug/`、`agents/change/`、`agents/ui/` |
| `integrations/llm/` | LLM 接入 | `integrations/llm/langchain_client.py`（OpenAI 兼容客户端）、`integrations/llm/compat.py`、`integrations/llm/prompts.py` |
| `integrations/vector_store/` | 向量检索（可选能力） | `integrations/vector_store/faiss_store.py`、`integrations/vector_store/chroma_store.py`、`integrations/vector_store/manager.py`、`integrations/vector_store/rag_enhancer.py`；默认索引落在 `data/vector_index/` |
| `core/` | 兼容层（旧领域模型） | `core/models/`；仅被 `bug` / `change` / `iteration` 等旁路模块引用，新代码不建议依赖 |
| `utils/` | 通用工具 | `utils/structured_output.py`（JSON 提取 + 校验 + 重试）、`utils/network_guard.py`（SSRF 防护）、`utils/document_parser/`（PDF/Word/MD 解析）、`utils/ui_parser/`（原型图解析）、`utils/redis_cache.py`、`utils/logger.py`、`utils/validators.py` |
| `config/` | 配置 | `config/settings.py`（pydantic-settings，环境变量唯一入口）、`config/prompts.yaml`、`config/logging.yaml`、`config/env/` |
| `migrations/` | Alembic 迁移 | `migrations/env.py`、`migrations/versions/`（8 个版本，含幂等迁移与互斥锁） |
| `tests/` | 测试 | `tests/api/`、`tests/unit/`、`tests/integration/`、`tests/agents/`、`tests/e2e/`，38 个文件 |
| `frontend/` | Vue 3 前端 | `frontend/src/views/`（14 个页面）、`frontend/src/router/routes.ts`、`frontend/src/api/`、`frontend/src/stores/`、`frontend/src/i18n/` |
| `tools/e2e/` | UI 冒烟脚本 | `tools/e2e/ui_smoke.py`、`tools/e2e/run_ui_smoke.ps1` |
| `deploy/` | 部署辅助脚本 | `deploy/deploy_ecs.sh`、`deploy/reqtest-api.service`、`deploy/verify_ecs.py`、`deploy/db_check.py` |
| `scripts/` | 运维、校验与一次性脚本 | `scripts/gen_project_facts.py`、`scripts/check_doc_drift.py`、`scripts/smoke_real.py`；其余见「已知结构遗留」 |

## 四、技术栈（以代码为准）

| 层 | 实际选型 | 说明 |
|---|---|---|
| Web 框架 | FastAPI + Uvicorn | `api/main.py` 创建应用，启动事件内含迁移 |
| ORM | SQLAlchemy 2.0 | 声明式 `Mapped` 风格，实体位于 `data/entities/` |
| 数据校验 | Pydantic v2 | `api/models.py` 为对外契约 |
| 数据库 | **默认 SQLite**（`sqlite:///./data/reqtestagent.db`） | 通过 `DATABASE_URL` 可切 PostgreSQL / MySQL；迁移脚本对 SQLite 与 PostgreSQL 均做了幂等处理 |
| 缓存 | Redis（可选） | `REDIS_URL` 未配置或连接失败时自动降级为进程内内存缓存 |
| 向量检索 | FAISS（`faiss-cpu`，可选） | `chroma_store.py` 保留但非默认路径；未初始化索引时相关功能降级 |
| AI 编排 | LangChain + LangGraph 1.x + SQLite checkpointer | 图定义见 `orchestrator/graph/graph.py` |
| 前端 | Vue 3.5 + TypeScript 5.6 + Element Plus 2.8 + Pinia 2 + Vite 6 | 脑图使用 `simple-mind-map` 0.14.0-fix.3（MIT） |
| 测试 | pytest + Vitest + Playwright | 后端 276 passed；前端 53 条单测 + UI 冒烟 |
| 部署 | Docker 多阶段构建 + compose（api + db + redis） | 线上 ECS + Nginx |

## 五、数据模型（24 张表）

| 分组 | 表 |
|---|---|
| 用户与认证 | `users`、`login_logs`、`user_profile_drafts` |
| 项目与需求 | `projects`、`requirements` |
| 脑图与追溯 | `mind_maps`、`mindmap_versions`、`workflow_mind_maps` |
| 用例与版本 | `test_cases`、`test_case_versions`、`test_case_drafts`、`test_case_audits`、`workflow_test_cases` |
| 套件与执行 | `test_suites`、`suite_case_relations`、`test_runs`、`test_executions` |
| 模型配置 | `llm_provider_configs`、`user_llm_task_models` |
| 旁路能力 | `bugs`、`workflow_analyses`、`deep_analysis_records`、`iteration_records`、`test_verification_records` |

## 六、启动方式

```bash
# 0) 依赖（Python 3.10）
python -m venv .venv310
.venv310/Scripts/pip install -r requirements.txt -r requirements-dev.txt

# 1) 配置：复制模板后填 LLM_API_KEY / SECRET_KEY
cp .env.example .env

# 2) 后端（在仓库根目录，不要 cd backend）
.venv310/Scripts/python -m uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload

# 3) 前端
cd frontend && npm install && npm run dev
```

启动时会自动执行 `alembic upgrade head`（见 `data/schema.py`），**不再调用 `create_all()`**。
因此数据库结构变更必须先写迁移，否则启动后表结构与 ORM 不一致。

## 七、改动落点速查

| 我要改… | 应该动 |
|---|---|
| 新增一个接口 | `api/routes/*.py` 加路由 → `api/main.py` 确认注册（若为新模块）→ `api/models.py` 补契约 |
| 修改业务规则 | `services/<domain>_service.py`，不要写在路由里 |
| 新增数据表 | `data/entities/` 建实体 → 写 Alembic 迁移 → 跑 `alembic upgrade head` |
| 调整工作流节点/连边 | `orchestrator/graph/graph.py` 与 `nodes.py` 成对改，注意 `_after_*` 条件边 |
| 改提示词 | `config/prompts.yaml`（静态）/ `services/workflow_service.py`（内联） |
| 新增页面 | `frontend/src/views/` → `frontend/src/router/routes.ts` → `frontend/src/layouts/SidebarNav.vue` 菜单 |
| 改模型选择优先级 | `services/llm_config_resolver.py` |

## 八、已知结构遗留（如实记录，未清理）

写在这里是为了避免"文档描述很干净、实际有垃圾"的二次漂移：

| 项 | 现状 | 建议 |
|---|---|---|
| `scripts/` 下 30 余个脚本 | 含大量一次性调试脚本（`debug_pw.py`、`check_pw2.py`、`reset_user.py`）；保留 `smoke_real.py`、`verify_all.ps1`、迁移类脚本即可 | 归档到 `scripts/archive/` 或删除 |<!-- drift-ignore -->
| 空壳目录 | `orchestrator/api/routes/`、`core/repositories/`、`core/schemas/`、`integrations/{database,notification,test_platform,vector_db}/`、`agents/{bug_correlator,requirement_parser}/` 均为空目录 | 已确认为空，可直接删除 |<!-- drift-ignore -->
| `logs/pwtmp/` | pip 安装 greenlet 的临时产物（92 个 `.py`），已被 gitignore | 本地可删，不入库 |<!-- drift-ignore -->
| 运行产物 | `data/*.db`、`data/smoke_*.json|log`、`.coverage`、`htmlcov/`、`frontend-dist/` | 已纳入 `.gitignore` |

**已清理（2026-12-03）**：根目录曾长期堆放 11 个遗留文件（8 个 `test_*.py` 手工验证脚本、
`temp_api_test.py`、`check_test_users.py`、`demo.py`、内容仅一行的 `query`，以及一个
10 个 fixture 在 `tests/` 中零引用的根级 `conftest.py`）。已全部 `git rm` 删除，
删除后全量测试仍为 276 passed / 1 skipped。需要追溯可从 git 历史恢复。

## 九、文档真实性规约

为防止再次出现"文档写一套、代码是另一套"，本仓库约定：

1. 结构、数量类描述**只能来自** `scripts/gen_project_facts.py` 生成的区块，不允许手写。
2. 状态描述使用六态：`DONE` / `PARTIAL` / `UI_ONLY` / `MOCK` / `NOT_CONNECTED` / `UNVERIFIED`，详见 `docs/IMPLEMENTATION_STATUS.md`。
3. CI 的 `docs-drift` job 会校验：基线文件是否过期、结构文档提到的路径是否真实存在。任一不符则构建失败。
4. 一次性审计快照（`docs/CODEBASE_AUDIT.md`、`docs/audit/*`）是**带日期的历史记录**，不作为当前事实，也不再回改。
