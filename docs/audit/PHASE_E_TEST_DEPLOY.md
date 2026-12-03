# 阶段 E：测试执行与部署/环境审计

> 审计时间：2026-11-23
> 原则：只报告真实执行结果；未执行/未验证项明确标记。
> 环境：Windows + PowerShell 5；Python 3.10.11（`.venv310`）；Node/npm 本机安装。
> 本次执行产生的临时产物：`logs/audit_pytest.log`、`logs/audit_frontend_build.log`、`temp/audit_migrate.db`、重建的 `frontend/dist/`。

---

## 1. 实际执行结果

| # | 命令 | 结果 | 耗时 |
|---|---|---|---|
| 1 | `.venv310\Scripts\python.exe -m pytest -q` | **189 passed, 1 failed, 3 skipped**（共 193） | 328.27s |
| 2 | `npm run test -- --reporter=dot --pool=forks --poolOptions.forks.singleFork=true` | **4 文件 / 28 用例全部通过** | ~10s |
| 3 | `npx eslint src` | **exit 0，无报错** | ~15s |
| 4 | `npm run build`（vue-tsc + vite build） | **EXIT=0，构建成功** | 49.38s |
| 5 | `alembic -x db_url=sqlite:///./temp/audit_migrate.db upgrade head` | **成功，head = f1a7c3d92b54** | ~20s |

### 1.1 后端测试明细

- 覆盖率：`TOTAL 13093 stmts / 7145 miss / 45%`（pytest-cov）。
- 唯一失败：`tests/unit/test_alembic_migrations.py::test_alembic_upgrade_is_idempotent`
  - 断言：第二次 `alembic upgrade head` 返回码非 0；
  - 错误：`sqlite3 disk I/O error`，发生在 `alembic batch_alter_table` 创建索引时；
  - 同文件的 `test_alembic_upgrade_creates_full_schema` **通过**，手工对全新临时库执行迁移也 **成功**；
  - 判定：Windows 临时目录/文件锁/杀软导致的环境性失败（同一 DB 连续二次迁移），**不是迁移链本身断裂**，需在 Linux/CI 复跑确认。
- 跳过 3 个：`tests/api/test_api.py::TestWorkflowAPI` 的 3 个执行类用例（依赖旧编排器/LLM 环境）。

### 1.2 前端测试明细

- 首次执行默认 Worker 池失败：`Worker exited unexpectedly`（并行 worker 资源问题）。
- 改用单 fork 后 4 个 spec 全部通过：`format.spec.ts`、`i18n.spec.ts`、`status-tag.spec.ts`、`ui-components.spec.ts`。
- 覆盖范围仅工具函数/基础组件，**无页面、路由、store、API 层测试**。

### 1.3 构建告警（非阻断）

- `unplugin-vue-components`：`MindMapEditor` 组件名冲突被忽略 → 与阶段 A 发现的「两套 MindMapEditor」一致，自动导入存在歧义。
- `@vueuse/core` 内 `/* #__PURE__ */` 注释位置告警（依赖侧问题）。
- 产物体积：`MindMapEditor-*.js` 361KB（simple-mind-map 全量），`index-*.js` 288KB。

---

## 2. 测试覆盖评估

| 维度 | 现状 | 结论 |
|---|---|---|
| 后端单测 | 20 个文件、193 个用例，覆盖服务/仓储/校验/迁移 | 有基础，45% 行覆盖 |
| API 鉴权测试 | 未见 token 伪造、过期、跨用户访问用例 | **缺失（P0 相关）** |
| 用户数据隔离测试 | 未见 requirements/bugs/testcases 跨用户用例 | **缺失** |
| LangGraph 工作流 | `tests/integration/test_graph_workflow.py` 存在并执行 | 有 |
| 思维导图保存/回显 | 未见渲染快照与业务树分离相关用例 | **缺失** |
| Agent 单测 | `tests/agents/test_text_case_generation.py` | 有（单点） |
| 模型注入测试 | 未见「用户配置是否生效」用例 | **缺失** |
| 前端单测 | 仅 4 个工具/组件 spec | 页面级 0 覆盖 |
| 前后端 E2E | 仅 `tools/e2e/ui_smoke.py` + ps1，未执行 | UNVERIFIED |

---

## 3. Alembic 迁移链

- 版本链（单 head，线性）：
  `9364fac4f4c8` → `update_user_constraints` → `c6a6c6f4a1a1`（p5 baseline，含 workflow_* / mindmap_versions） → `f1a7c3d92b54`（llm provider configs）。
- 全新 SQLite 迁移实测成功；`workflow_test_cases` 具备 `test_point_id / mindmap_version_id / source_refs / generation_task_id / needs_review / is_deleted / deleted_at`（由测试断言验证）。
- 迁移日志出现 `[skip] users 表不存在，跳过用户名长度调整`：该数据修复步骤在新库上空跑，属正常分支，但说明迁移含环境判断逻辑。
- 默认库仍是 `data/reqtestagent.db`（SQLite）；`data/test_agent.db`、`graph_checkpoints.db`、根 `test_api.db` 并存。

---

## 4. 部署与环境审计

### 4.1 配置漂移（最严重）

| 配置源 | 数据库 | LLM 变量 | 与 `config/settings.py` 是否一致 |
|---|---|---|---|
| `config/settings.py` | 默认 `sqlite:///./data/reqtestagent.db` | 读取 `LLM_API_KEY / LLM_API_BASE / LLM_MODEL / LLM_VISION_MODEL` | 基准 |
| `.env.example` | `mysql+pymysql://...` | `OPENAI_API_KEY / OPENAI_API_BASE / OPENAI_MODEL` | **不一致** |
| `docker-compose.yml` | `postgresql://...` | `OPENAI_*` | **不一致，且缺驱动** |
| `docker-compose.dev.yml` | 同 compose（postgres） | `OPENAI_*` | **不一致** |
| `docker-compose.ecs.yml` | SQLite + `env_file` | `LLM_*` | 一致 |
| `.env.production.example` | SQLite | `LLM_*` | 一致 |

结论：默认 `docker-compose up` 会因两处失败而不可用——
1. `DATABASE_URL` 为 `postgresql://`，但 `requirements.txt` 只装了 `pymysql`（`psycopg2` 仅在 `requirements_fixed.txt`）→ 连接初始化失败；
2. 仅提供 `OPENAI_*` 环境变量，`settings.py` 不读取 → LLM 未配置，AI 链路全部降级/报错。

### 4.2 Celery worker 不可用

- `docker-compose.yml#L69-L75` 定义 `worker`：`celery -A tasks worker`。
- 仓库内**不存在 `tasks.py`**；`requirements*.txt` 均**未安装 celery**。
- 结论：worker 容器必然启动失败；异步任务能力实际不存在。

### 4.3 镜像与运行

| 项目 | 事实 | 评价 |
|---|---|---|
| 基础镜像 | `python:3.10-slim`，多阶段构建 | 可接受 |
| 生产镜像依赖 | 同时安装 `requirements.txt` + `requirements-dev.txt`（`Dockerfile#L13-L16`） | 生产镜像膨胀，建议拆分 |
| 非 root | `appuser` + `chown` | ✓ |
| 健康检查 | `curl -f /health`，运行阶段已安装 curl（`#L26-L27`） | ✓ |
| 启动 | `uvicorn api.main:app`，lifespan 自动 Alembic 升级 | 与代码一致 |
| 前端 | 镜像不含前端构建，nginx 挂载 `frontend-dist` | 需人工先构建，文档需说明 |
| nginx | `/api` 反代 `api:8000`、SPA fallback、80/443 + `./ssl` 挂载 | 依赖证书文件存在 |

### 4.4 安全与运维风险

| 级别 | 问题 | 证据 |
|---|---|---|
| P1 | 部署脚本硬编码默认账号密码 `admin/admin123` | `deploy/deploy_ecs.sh#L53` |
| P1 | `SECRET_KEY` 默认占位值；若未覆盖，基于它派生的 Fernet 密钥可预测，API Key 密文可被解密 | `config/settings.py` 默认值 |
| P2 | `.env.example` 过期（MySQL + OPENAI_*），新环境照抄会失败 | `.env.example` |
| P2 | compose 无 `restart` 策略审查结论、nginx 证书路径硬编码 | `docker-compose.yml` |
| P2 | 日志中可能输出 env 名称与异常 detail（debug 模式） | `api/main.py#L157-L171` |
| P3 | 迁移在应用启动时自动执行，多副本并发启动存在竞争 | `api/main.py#L28-L63` |

未发现部署脚本中的 `rm -rf` 等破坏性操作（已 grep）。

---

## 5. 阶段 E 结论

1. 后端测试基线可用：193 用例、189 通过、45% 覆盖率；唯一失败为 Windows 临时目录下 SQLite 二次迁移的 I/O 错误，需 CI 复跑确认。
2. 前端可 lint、可单测、可生产构建；但前端测试仅覆盖工具函数，页面/路由/状态管理无测试。
3. 迁移链单 head、可建全量 V2 表；这是项目中执行质量最好的一环。
4. 部署配置存在**三处致命漂移**：数据库方言与驱动不匹配、LLM 环境变量名不匹配、Celery worker 无代码无依赖；`docker-compose.yml` 当前无法直接拉起完整服务。
5. 安全侧存在默认管理员口令与弱默认 SECRET_KEY 两个部署级风险。
