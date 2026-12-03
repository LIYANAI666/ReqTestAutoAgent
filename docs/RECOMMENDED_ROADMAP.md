# 推荐优化路线图（2026-11-23）

> 依据：[CODEBASE_AUDIT.md](file:///e:/学习课件/ReqTestAutoAgent/docs/CODEBASE_AUDIT.md)、[REFACTOR_GAP_ANALYSIS.md](file:///e:/学习课件/ReqTestAutoAgent/docs/REFACTOR_GAP_ANALYSIS.md)、[IMPLEMENTATION_STATUS.md](file:///e:/学习课件/ReqTestAutoAgent/docs/IMPLEMENTATION_STATUS.md)
> 约束：不破坏现有 V2 主干（LangGraph、规划器、simple-mind-map、Alembic）；每项均可独立验收与回归。

---

## P0：阻断核心业务与安全

### P0-1 修复 Token 鉴权
- **状态**：✅ 已于 2026-11-23 实施。令牌改为 `v1.<payload>.<HMAC-SHA256>`（含 exp/jti），中间件统一验签，`workflow.py` 改走 `Depends(get_current_user_id)`，移除匿名兜底；新增 4 条回归测试（伪造/篡改/过期/合法），`tests/api` 全量 100 passed / 3 skipped。
- **问题**：token 为 `user_id.uuid`，无签名、无过期，`verify_token` 仅按 user_id 查库；workflow 路由自行解析且匿名兜底。
- **影响**：任意伪造可越权登录；所有隔离措施失效。
- **建议**：改用签名 token（JWT 或 itsdangerous，含 exp/jti），统一 `get_current_user` 依赖；删除 `workflow.py#L19-L25` 的本地解析。
- **涉及文件**：`services/auth_service.py`、`api/dependencies.py`、`api/main.py`、`api/routes/workflow.py`、前端 `utils/http.ts`。
- **依赖**：无。
- **验收**：伪造 token → 401；过期 token → 401；所有 `/api/v1` 非公开路由必须依赖 `get_current_user`。
- **回归**：`tests/api/test_auth*.py` + 新增伪造/过期/匿名用例。

### P0-2 补齐用户数据隔离
- **状态**：✅ 核心范围已于 2026-11-23 实施。requirements/bugs 全部接口、旧 `/testcases` 列表/详情/改/删/恢复、`/testcases/stats`、套件列表、LangGraph 任务查询/确认/取消均已按 user_id 隔离；新增 4 条跨用户回归测试，`tests/api` 104 passed / 3 skipped。
- **剩余**：`changes`、`ui-tests`、`deep-analysis`、`comprehensive` 四组旁路接口已由 P0-1 中间件强制登录，但内部查询仍未按 user_id 收敛（前端无调用，建议 P2-1 直接废弃）。
- **问题**：requirements（5 个接口）、bugs（6 个）、旧 `/testcases` 列表与详情、`/testcases/stats`、`/testcases/suites` 无 user 过滤；LangGraph 任务无所有权校验。
- **影响**：跨用户读取/修改/删除。
- **建议**：所有查询强制 `user_id` 过滤；工作流任务比对 `state["user_id"]`；旧窄接口若保留则下线或补隔离。
- **涉及文件**：`api/routes/requirement.py`、`bug.py`、`testcases.py#L290-L323/L1778-L1820`、`workflow_graph.py`、`orchestrator/graph/service.py`。
- **依赖**：P0-1。
- **验收**：两个用户 A/B 交叉访问全部返回 403/404；列表只含本人数据。
- **回归**：新增 `tests/api/test_user_isolation.py`（覆盖需求/BUG/用例/工作流任务）。

### P0-3 收敛用例数据模型（双库合一）
- **状态**：✅ 已于 2026-11-23 按方案 B 实施。`test_cases` 补齐 V2 追溯字段；新增 `services/testcase_persistence.py` 供线性与 LangGraph 共用，生成结果直写用例库；`workflow_test_cases` 转为历史只读并迁移历史数据；前端删除 `batchCreateLibrary` 复制；新增 3 条回归测试。
- **问题**：AI 生成写 `workflow_test_cases`，页面读写 `test_cases`；靠前端 `batchCreateLibrary` 复制，V2 字段丢失。
- **影响**：追溯失效、数据双写不一致、LangGraph 成果无入口。
- **建议**：以 `workflow_test_cases` 为唯一用例域（补 `project_id`），迁移旧表数据；提供统一 `testcase_service`；前端 TestCasesView 切换数据源；删除复制逻辑。
- **涉及文件**：`data/entities/testcase_entity.py`、`workflow_entity.py`、`api/routes/testcases.py`、`workflow_cases.py`、`services/workflow_service.py#L629-L816`、`frontend/src/views/TestCasesView.vue`、新增迁移。
- **依赖**：P0-1；数据迁移脚本；Alembic 新版本。
- **验收**：页面展示的用例含 `test_point_id/mindmap_version_id/source_refs`；生成→查看→编辑→删除全在同一表；旧数据无损迁移。
- **回归**：`tests/api/test_testcases*.py`、`test_workflow_cases.py`、`test_graph_workflow.py` + 迁移回滚测试。

### P0-4 让默认部署可运行
- **状态**：✅ 配置已于 2026-11-23 对齐（容器实际启动因本机无 Docker 标记 UNVERIFIED）。补充 `psycopg2-binary`；compose/env 全部改用 `LLM_*`；移除不存在的 Celery worker；默认 compose 收敛为 api+db+redis（前端与证书由 ECS 宿主 Nginx 承担）；启动时对默认 `SECRET_KEY` 告警；三个 compose 文件通过 YAML 解析校验。
- **问题**：compose 用 `postgresql://` 但依赖缺 `psycopg2`；compose 只给 `OPENAI_*` 而 settings 读 `LLM_*`；worker 引用不存在的 `tasks` 且未装 celery。
- **影响**：`docker-compose up` 无法启动；AI 链路无配置。
- **建议**：统一默认方案（建议 SQLite+Redis 或补齐 postgres 驱动）；env 名与 settings 对齐；移除 worker 或实现 `tasks.py` + celery 依赖；同步 `.env.example`。
- **涉及文件**：`docker-compose.yml`、`.env.example`、`requirements.txt`、`config/settings.py`、`deploy/`。
- **依赖**：无。
- **验收**：全新机器按 README 执行 compose 后 `/health` 200，能完成一次上传→脑图。
- **回归**：部署冒烟脚本 + `/health` 检查。

---

## P1：核心体验与架构稳定

### P1-1 模型配置全覆盖
- **状态**：✅ 已于 2026-11-23 实施。`get_llm_client` 支持上下文用户解析；中间件按请求绑定用户，Agent 初始化自动使用用户模型；LangGraph 生成与补生成节点从 `state.user_id` 绑定；新增 5 条回归测试。
- **问题**：LangGraph 生成未传 user_id；8 个 Agent 无 user 维度。
- **影响**：用户自配模型在主生成路径不生效。
- **建议**：`BaseAgent.__init__(user_id)`；Agent 工厂统一取 `get_llm_client(user_id)`；`nodes.py` 生成节点传入 `state["user_id"]`。
- **涉及文件**：`agents/base/base_agent.py`、各 Agent、`orchestrator/graph/nodes.py`、`services/workflow_service.py`。
- **依赖**：P0-1。
- **验收**：为 A/B 用户配置不同模型，日志/响应可区分实际模型；无配置时回退全局。
- **回归**：新增 `tests/unit/test_llm_injection.py`。

### P1-2 补齐工作流缺失节点
- **状态**：✅ 已于 2026-11-23 实施。新增 `analyze_function_hierarchy`（11/11 节点），从确认版脑图推导主/子功能层级并落库，规划器优先消费层级；需求事实改为用户模型抽取，不可用时降级确定性事实；`p7_hierarchy` 迁移可升可降；新增 3 条层级单测。
- **问题**：无 `analyze_function_hierarchy`；`analyze_requirements` 不调 LLM。
- **影响**：主/子功能层级来自脑图字符串，无独立需求事实与功能结构建模。
- **建议**：新增节点与 State 字段；产出 `function_hierarchy` 供规划器使用；需求事实单独结构化。
- **涉及文件**：`orchestrator/graph/{graph,nodes,state}.py`、`services/test_planning_service.py`。
- **依赖**：P1-1。
- **验收**：图中出现 11 节点；层级结构落库/进入规划输入。
- **回归**：`tests/integration/test_graph_workflow.py` 扩展。

### P1-3 脑图快照与稳定性
- **状态**：✅ 已于 2026-11-23 实施。`MindMapView` 保存时分别提交 `structure`（业务树：text+稳定 node_id）与 `map_data`；缺失节点 ID 改为按树路径确定性派生；新增 `beforeunload` 与既有路由守卫拦截未保存离开；新增 1 条 API 测试验证结构分离；前端构建与 28 条单测通过。
- **问题**：保存时业务树兼作渲染快照；随机 node_id 兜底；无离开保护。
- **建议**：保存时由适配层同时导出业务树与渲染快照；缺失 ID 用确定性 UUIDv5；`beforeunload`/路由守卫拦截 dirty。
- **涉及文件**：`frontend/src/views/MindMapView.vue`、`components/mind-map/mindMapAdapter.ts`、`api/workflow.ts`。
- **依赖**：无。
- **验收**：版本快照含独立渲染数据；刷新/回显布局一致；未保存离开有提示。
- **回归**：新增前端单测（adapter 双向转换）+ 手工回归清单。

### P1-4 用例生成幂等与编号
- **状态**：✅ 已于 2026-11-23 复验并补齐。`persist_results` 改为按分析维度幂等替换；校验失败用例不入库；批次内重复 `case_no` 自动改号；新增 3 条回归（过滤/全无效失败/重复编号）。
- **问题**：`case_no` 按 count 递增；重复生成编号冲突；invalid 用例仍落库。
- **建议**：按 `(analysis_id, test_point_id)` 唯一约束 + 重新生成前软删/替换；校验失败用例不入库或标记 `invalid` 不展示。
- **涉及文件**：`orchestrator/graph/nodes.py#L448-L565`、`workflow_entity.py`、迁移。
- **依赖**：P0-3。
- **验收**：同一分析重复生成 N 次，用例数与编号稳定；invalid 不入库。
- **回归**：`test_graph_workflow.py` + 新增幂等用例。

---

## P2：优化与收敛

### P2-1 架构收敛与死代码清理
- **状态**：✅ 完成（2026-11-24）。已删除：死路由 `api/routes/testcase.py`；旁路路由 `change / ui_test / comprehensive_testcases / deep_analysis / mindmap_poc` 及其文件与测试；7 个孤儿页（Dashboard、TestCases、Requirements、RequirementWorkflow、Suites、TestRuns、MindMapPoc）；旧 `components/MindMapEditor.vue`；仅被孤儿页引用的 `api/deepAnalysis.ts / mindmapPoc.ts / requirement.ts`。**旧编排器已下线**：删除 `orchestrator/main_orchestrator.py`、`orchestrator/workflow_state.py`、`orchestrator/api/`、`core/state_graph.py` 及对应旧测试；`api/main.py` 移除旧 `/api/v1/workflows` 路由注册；`tests/api/test_api.py` 用例改写为 LangGraph `/api/v1/workflow/graph/*` 接口。**Redis 已合并为一套**：仅保留 `utils/redis_cache.py`，删除 `services/redis_cache.py`，用例库缓存失效改用 `get_redis().delete_pattern`。**`SOURCE_EXTRACT/` 快照已清理**（376 个文件，仅余空目录壳，git 不跟踪）。全量 pytest 194 passed / 1 skipped。
- **问题**：三套工作流、两套 Redis、两套脑图实现、死路由 `testcase.py`、7 个孤儿页、空目录、`SOURCE_EXTRACT/`。
- **建议**：保留 `graph` 为唯一 V2 主干；`main_orchestrator` 与 `state_graph` 归档删除；缓存与脑图逻辑各留一套；清理孤儿页与旧组件。
- **涉及文件**：阶段 A §6 清单。
- **依赖**：P0-3。
- **验收**：构建无组件名冲突；仓库无未引用路由/页面；目录与文档一致。
- **回归**：全量 pytest + 前端 build。

### P2-2 i18n 与导航收敛
- **状态**：✅ 完成（2026-11-24）。下线 `GenerateTest.vue`（5 条 `/generate/*`）、`WorkflowCases.vue`（`/workflow-cases` 与 `api/workflowCases.ts`）、`TestVerification.vue`（`/verification`）；`MindMapReview` 纳入工作区菜单「需求转用例」，生成完成跳转 `/testcases`。i18n 补齐 `Login`、`Profile`、`TestCaseDetail`、`MindMapReview`、`MindMapEditor`，新增 `login.* / profile.* / caseDetail.* / workflow.* / mindmapEditor.*` 键；`vue-tsc + vite build` 通过，vitest 28 用例通过，模板层无硬编码中文（仅注释、后端枚举值与语言自称保留）。
- **问题**：词典完整但多页硬编码中文；关键功能不在菜单。
- **建议**：抽取硬编码文案；把 MindMapReview/WorkflowCases/TestVerification 纳入导航或下线；统一 `/generate/*` 处理。
- **涉及文件**：`views/*.vue`、`i18n/*.ts`、`layouts/SidebarNav.vue`、`router/routes.ts`。
- **验收**：切换 en-US 后无中文残留（允许数据内容）；菜单覆盖所有正式功能。
- **回归**：`i18n.spec.ts` + 手工巡检。

### P2-3 安全与运维加固
- **状态**：✅ 完成（2026-11-24）。新增 `utils/network_guard.py`：Base URL 保存/连接测试前校验，拒绝内网/本机/保留地址（`ALLOW_PRIVATE_LLM_ENDPOINTS` 控制本地 Ollama 放行）；`ENVIRONMENT=production` 时 `SECRET_KEY` 为空/占位/短于 32 位则启动失败；部署脚本（含 ECS SSH、初始化账号）全部改为环境变量注入，删除明文口令脚本 `check_pw.py`；生产镜像不再安装 `requirements-dev.txt`；`upgrade_database` 增加互斥锁（SQLite 锁文件 / PostgreSQL advisory lock），新增 `AUTO_MIGRATE_ON_STARTUP` 开关。新增单测覆盖 URL 校验、密钥校验、迁移锁；全量 pytest 通过。
- **问题**：连接测试 SSRF；`SECRET_KEY` 默认值；部署脚本硬编码 `admin/admin123`；生产镜像装 dev 依赖；启动自动迁移多副本竞争。
- **建议**：base_url 白名单/内网地址拦截；启动强制校验 SECRET_KEY；移除默认口令；拆分 requirements；迁移改为发布步骤或加锁。
- **涉及文件**：`services/llm_provider_service.py`、`config/settings.py`、`deploy/deploy_ecs.sh`、`Dockerfile`、`api/main.py`。
- **验收**：内网地址请求被拒绝；未设 SECRET_KEY 启动失败；脚本无明文口令。
- **回归**：`tests/api/test_llm*.py` + 部署检查清单。

### P2-4 测试补齐
- **状态**：✅ 完成（2026-11-26）。基线 216 passed / 覆盖率 45%；新增鉴权中间件验收（缺失/非 Bearer/伪造 token → 401，合法 token 放行）、模型配置安全验收（内网地址/非 http 协议 → 400，连通性测试返回 failed 不发请求）；前端新增 http 拦截器（Bearer 注入、401 清理缓存并跳转）、user store、脑图适配器共 12 条用例，并修复 `http.ts` 残留中文。`pytest.ini` 增加 `--cov-fail-under=45` 锁定基线；后端 228 passed / 1 skipped，前端 40 用例通过、build 成功。E2E 未引入（仓库无 Playwright/Cypress 依赖，另行排期）。
- **问题**：无安全/隔离/模型注入/脑图/页面测试；45% 覆盖率。
- **建议**：优先补 P0/P1 验收用例；前端加 store/adapter/页面关键路径测试；恢复 E2E smoke。
- **验收**：P0 场景全部有自动化用例；覆盖率不低于当前且关键模块提升。
- **回归**：CI 全量执行。

---

## P3：未来规划

1. **用例执行闭环**：执行引擎/结果回写/统计报表；与 `test_runs` 统一。（🟡 阶段 1 完成 2026-11-26：`/api/v1/testcases/runs` 与 `/executions` 补齐鉴权与用户隔离、创建批次写入 `user_id`、回填结果自动聚合统计并置 `in_progress`、新增 `/runs/{run_id}/finish` 结算完成与耗时；新增 4 条接口测试。阶段 2 完成 2026-11-26：新增 `GET /runs/{run_id}` 详情接口（含执行明细 + 用户隔离）；前端新增「测试执行」页（`/test-runs`：批次列表、新建批次、详情抽屉、录入结果、结束批次）；`runApi`/`suiteApi`/类型定义对齐后端契约。✅ 阶段 3 完成 2026-11-30：新增 `POST /runs/{run_id}/import-junit`（JUnit XML 解析、`classname`/`name` 严格匹配 `test_id`、未匹配清单回报、同批次重复用例覆盖、5MB 上限与 DTD/ENTITY 拦截）；前端批次详情支持导入 JUnit 并展示匹配摘要，批次列表与执行明细支持 CSV 报表导出（抽取 `utils/csv.ts` 复用）；新增 7 条接口测试）
2. **用例版本管理**：生成批次版本、对比与回滚。（✅ 2026-11-26：新增 `test_case_versions` 快照表（迁移 `p8_case_versions`）与 `TestCaseVersionService`；创建/更新/软删自动记录快照，新增版本列表、版本快照、按版本回滚三个接口（回滚后 version+1 并记录 rollback）；硬删除与编号重排同步处理版本表；新增 5 条接口测试。✅ 2026-11-30 前端接入：用例详情页新增「版本历史」区块（版本/动作/操作人/时间、快照查看抽屉、任意两版本对比、回滚二次确认）；对比支持「历史版本 vs 当前用例」；新增 `utils/versionDiff.ts` 与 9 条单测）
3. **Prompt 治理**：启用 `config/prompts.yaml` 或迁移为模板库，带版本与评测。（✅ 2026-11-26：`PromptManager` 支持 YAML 覆盖 + 版本号 + 异常回退 + `reload()`；`scripts/export_prompts.py` 由内置模板生成 `config/prompts.yaml`（10 个模板、与代码逐字一致）；新增 `PROMPTS_ENABLED / PROMPTS_FILE` 配置；单测覆盖覆盖/版本/回退/漂移校验。A/B 评测可通过切换 `PROMPTS_FILE` 指向不同版本文件实现）
4. **结构化输出**：为每个 Agent 定义 Pydantic 输出模型 + 解析失败重试/修复。（✅ 2026-11-26：新增 `utils/structured_output.py`（JSON 提取 + Pydantic 校验 + 一次修复重试 + attempts/repaired 指标）与 `orchestrator/graph/schemas.py`（GeneratedCase/CaseList）；LangGraph 用例生成链路已接入，解析失败自动追加上次输出与错误原因重试一次，仍失败按原语义返回空列表；新增 8 条单测。其余 Agent 可按同一 helper 增量接入）
5. **任务级模型路由**：分析/生成/视觉分别选模型；Ollama 本地模型适配。（✅ 2026-11-26：新增 `LLM_TASK_MODELS`（JSON 映射）与 `settings.task_model_overrides()`；`get_llm_client(task=...)` 按任务覆盖模型并复用用户 base_url/api_key，缓存按 (用户, 任务) 隔离；已接入需求解析、深度分析、用例生成、LangGraph 生成链路；未配置时行为不变。视觉模型沿用既有 `LLM_VISION_MODEL`。✅ 2026-11-30 用户级任务模型：新增 `user_llm_task_models` 表（迁移 `p9_user_task_models`）与 `LLMTaskModelService`；新增 `GET/PUT /api/v1/llm/task-models`；优先级为用户任务模型 > 全局 `LLM_TASK_MODELS` > 用户默认模型，缓存签名纳入任务映射；前端模型管理页新增「任务模型」卡片（分析/生成/视觉，支持选择或自定义模型名，留空跟随默认））
6. **CI/CD**：pytest + vitest + build + alembic 双次迁移 + E2E smoke 全流程。（✅ 2026-11-26：新增 `.github/workflows/ci.yml`，含 backend / frontend / migrations 三个 job；新增 `scripts/ci_check.ps1` 本地一键校验。✅ 2026-11-30 E2E smoke 接入：新增 `@playwright/test` 与 `frontend/playwright.config.ts`（自动拉起 uvicorn + vite preview）、`scripts/seed_e2e_user.py`（幂等种子用户）、`frontend/e2e/smoke.spec.ts`（API 取 token 注入 localStorage，四个页面只读断言）；CI 新增 `e2e` job，本地新增 `scripts/e2e_smoke.ps1`）

---

## 建议执行顺序

```
P0-1 鉴权 → P0-2 隔离 → P0-3 用例单库 → P0-4 部署
   → P1-1 模型注入 → P1-2 缺失节点 → P1-4 生成幂等 → P1-3 脑图快照
   → P2-1 收敛清理 → P2-4 测试补齐 → P2-2 i18n/导航 → P2-3 安全运维
   → P3 规划项
```

理由：先封安全口子与数据一致性，再补 AI 能力闭环，最后做架构收敛与体验优化；P2-1 必须晚于 P0-3，避免在双库未合并时删除旧实现。
