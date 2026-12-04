# ReqTestAutoAgent

> 需求驱动的 AI 测试设计平台：把 PRD / 需求文档 / UI 原型喂进去，自动产出**测试点脑图 → 测试用例**，并落到可管理的用例库与执行批次中。
>
> 它做的是**测试设计**（测什么、怎么测），不是测试执行引擎（不驱动 Appium/Selenium 跑用例）。

## 它解决什么问题

测试设计最耗时的不是写用例，而是三件事：需求读完不知道漏了什么、用例数量拍脑袋定、写出来的用例没法评审。

本项目的处理方式是把这个过程变成一条**可人工干预的流水线**：

1. **解析需求** — 支持 PDF / Word / Markdown / UI 原型图，抽取结构化事实。
2. **生成测试点脑图** — AI 输出功能层级树，**必须人工确认或编辑**才能继续（LangGraph interrupt）。
3. **规则式规划** — 不靠模型拍数字。按关键词匹配测试设计方法（等价类 / 边界值 / 决策表 / 状态迁移 / 场景法 / 错误推测），再按优先级算用例数，单场景设上限。
4. **分批生成 + 质量校验** — 按子功能分批调用模型，落库前做 6 项校验（字段完整、步骤可执行、预期可验证、标题去重、来源可追溯等），缺失点触发一轮定向补生成。
5. **沉淀与复用** — 用例进库，支持版本快照、对比、回滚；套件编排；执行批次；JUnit XML 结果回导。

## 快速开始

```bash
# 依赖（Python 3.10）
python -m venv .venv310
.venv310/Scripts/pip install -r requirements.txt -r requirements-dev.txt

# 配置
cp .env.example .env      # 填入 LLM_API_KEY、LLM_BASE_URL、LLM_MODEL、SECRET_KEY

# 后端：在仓库根目录执行（本项目是扁平单仓，没有 backend/ 目录）
.venv310/Scripts/python -m uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload

# 前端
cd frontend && npm install && npm run dev
```

- 数据库默认 `sqlite:///./data/reqtestagent.db`，通过 `DATABASE_URL` 可切 PostgreSQL / MySQL。
- 应用启动时自动执行 `alembic upgrade head`，**不要再用 `create_all()`**；改表必须先写迁移。
- 任何 OpenAI 兼容端点都能用（DashScope、DeepSeek、vLLM、Ollama 等）。Ollama 走内网地址需设 `ALLOW_PRIVATE_LLM_ENDPOINTS=true`。

## 技术栈

| 层 | 选型 |
|---|---|
| 后端 | FastAPI + SQLAlchemy 2.0 + Pydantic v2（扁平根级目录） |
| AI | LangChain + LangGraph 1.x（11 节点，SQLite checkpointer）+ OpenAI 兼容客户端 |
| 数据 | 默认 SQLite，可切 PostgreSQL / MySQL；Alembic 管理 8 个迁移 |
| 缓存 / 检索 | Redis（可选，失败降级内存）、FAISS（可选） |
| 前端 | Vue 3.5 + TypeScript + Element Plus + Pinia + Vite 6 + simple-mind-map |
| 部署 | Docker 多阶段构建 + compose（api + db + redis） |

## 测试与验证

```bash
# 后端
.venv310/Scripts/python -m pytest tests -q

# 前端
cd frontend && npm run typecheck && npm run test && npm run build

# 一键回归（pytest → typecheck → vitest → build → UI 冒烟）
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify_all.ps1
```

当前基线：**349 passed / 1 deselected**（deselect 的是需真实 LLM 的用例，DeepSeek 余额恢复后应为 350 passed），覆盖率约 48%（`pytest.ini` 锁定下限 45%）。

> Windows 下若用某些沙箱/安全软件运行，测试 teardown 删除 `test_api.db` 可能被拦截，
> 表现为 1 个 error 或后续用例失败；用普通终端或 `CODEBUDDY_SAFE_DELETE_ENABLED=false` 可复现干净结果。

## 当前现状与已知限制

诚实说明，避免误判成熟度：

| 项 | 状态 |
|---|---|
| 真实模型端到端联调 | **UNVERIFIED** — 仓库内无有效 Key；已用本地桩服务跑通全链路脚本 `scripts/smoke_real.py`，真实模型仍需一次带 Key 的验证 |
| 主链路（需求→脑图→用例→落库） | DONE，276 条测试覆盖 |
| JUnit 导入 / 批次执行 / 用例版本 | DONE |
| `bugs` / `changes` / `ui-tests` / `deep-analysis` | NOT_CONNECTED — 代码完整但路由未接入导航，属"写了没用" |
| 生产容器 | 与最新代码未同步，容器启动 UNVERIFIED |

完整逐项状态见 [`docs/IMPLEMENTATION_STATUS.md`](docs/IMPLEMENTATION_STATUS.md)。

## 项目结构

一级目录（完整目录树与模块说明见 [`PROJECT_STRUCTURE.md`](PROJECT_STRUCTURE.md)）：

<!-- BEGIN GENERATED:topdirs -->
| 目录 | 职责 |
|---|---|
| `api/` | HTTP 接口层：路由、请求/响应模型、鉴权中间件 |
| `services/` | 业务逻辑：用例规划、脑图、执行批次、模型配置 |
| `data/` | 数据访问：ORM 实体、仓储、迁移入口 |
| `orchestrator/` | LangGraph 工作流建图与节点实现 |
| `agents/` | 8 个 AI Agent（需求解析、用例生成、BUG 关联等） |
| `integrations/` | 外部集成：LLM 客户端、向量检索 |
| `core/` | 旧领域模型兼容层（新代码勿依赖） |
| `config/` | 配置与提示词（settings / prompts.yaml） |
| `utils/` | 工具：结构化输出、SSRF 防护、文档与原型解析 |
| `migrations/` | Alembic 迁移版本 |
| `tests/` | 后端测试（api / unit / integration / agents / e2e） |
| `tools/` | UI 冒烟脚本 |
| `deploy/` | 部署脚本与 systemd 配置 |
| `scripts/` | 运维脚本、事实统计与漂移校验 |
| `frontend/` | Vue 3 前端（页面 / 路由 / 状态 / i18n） |
<!-- END GENERATED:topdirs -->

## 事实统计

<!-- BEGIN GENERATED:facts -->
| 指标 | 实测值 | 口径 |
|---|---|---|
| Python 模块数 | 200 | 排除 .venv / node_modules / __pycache__ |
| API 路由模块 | 10 | `api/routes/*.py` |
| API 端点数 | 107 | `@router.get/post/put/delete/patch` |
| 数据表数量 | 24 | `data/entities/*.py` 的 `__tablename__` |
| Alembic 迁移版本 | 8 | `migrations/versions/*.py` |
| LangGraph 节点数 | 11 | `orchestrator/graph/graph.py` 的 `add_node` |
| 前端页面组件 | 14 | `frontend/src/views/*.vue` |
| 前端路由条目 | 14 | `routes.ts` 中带 component 的项 |
| 后端测试文件 | 45 | `tests/**/*.py` |
| 后端测试函数 | 336 | `def test_*` 计数 |
<!-- END GENERATED:facts -->

上述数字由 `scripts/gen_project_facts.py` 从源码统计，CI 会校验是否与代码一致（`docs-drift` job）。

## 文档索引

| 文档 | 性质 | 说明 |
|---|---|---|
| [`PROJECT_STRUCTURE.md`](PROJECT_STRUCTURE.md) | **当前事实** | 目录结构、模块职责、技术栈、改动落点 |
| [`docs/IMPLEMENTATION_STATUS.md`](docs/IMPLEMENTATION_STATUS.md) | **当前事实** | 逐项功能状态（六态标注）+ 证据 |
| [`docs/ARCHITECTURE_AND_CALL_CHAIN.md`](docs/ARCHITECTURE_AND_CALL_CHAIN.md) | 当前事实 | 一次请求的完整调用链 |
| [`DEPLOY.md`](DEPLOY.md) | 当前事实 | 部署步骤 |
| [`docs/DOC_DRIFT_REPORT.md`](docs/DOC_DRIFT_REPORT.md) | 治理记录 | 文档与代码漂移的盘点、修复与防复发机制 |
| [`docs/CODEBASE_AUDIT.md`](docs/CODEBASE_AUDIT.md)、`docs/audit/*` | 历史快照（2026-11-23） | 只读审计记录，不作为当前事实 |
| [`docs/V2_REFACTOR_LOG.md`](docs/V2_REFACTOR_LOG.md) | 历史归档 | V2 重构阶段与当时基线 |
| [`docs/interview_qa/`](docs/interview_qa/)、[`docs/learning_guide/`](docs/learning_guide/) | 学习材料 | 面试题与源码讲解，允许讨论未采用的方案 |
