# 功能实现状态表（2026-12-03）

> 状态定义：
> - **DONE**：真实实现，源码链路完整，有证据
> - **PARTIAL**：主链存在但关键能力缺失/不完整
> - **UI_ONLY**：只有界面或静态展示
> - **MOCK**：使用模拟/固定数据
> - **NOT_CONNECTED**：模块存在但未接入业务链路
> - **NOT_IMPLEMENTED**：未实现
> - **UNVERIFIED**：无法从当前环境验证
>
> **阅读须知（防止行号漂移误导）**
> 1. 第 1–62 行为 2026-11-23 审计快照，证据里的 `#Lxx-Lyy` 行号在后续改动后**可能已经偏移**，
>    请以函数名 / 方法名为准定位，不要直接跳到行号。
> 2. 第 63 行之后为滚动追加，记录按时间顺序变化，早期行的"测试证据"数字是当时基线，
>    不代表当前；当前基线见第 53 行与 `docs/_baseline.json`。
> 3. 状态变更必须同步更新"测试证据"列，禁止只改状态不补证据。

| # | 功能 | 状态 | 源码证据 | 调用入口 / API | 数据模型 | 测试证据 |
|---|---|---|---|---|---|---|
| 1 | 用户注册/登录 | DONE | `services/auth_service.py#L60-L243` | `/auth/register`、`/auth/login` | `users` | `tests/api/test_auth*.py` |
| 2 | Token 鉴权 | DONE | `auth_service.py` 的 `create_access_token`/`decode_access_token`（HMAC-SHA256 + exp）；中间件验签 `main.py#L132-L167`；`workflow.py` 统一 `Depends(get_current_user_id)` | 全局中间件 + `get_current_user_id` | — | `tests/api/test_auth_token.py`（伪造/篡改/过期/合法 4 条） |
| 3 | 图形验证码 / 短信 / 邮箱验证码 | DONE | `utils/captcha.py`、`auth.py` | `/auth/captcha`、`send-*` | 内存/Redis | `tests/api/test_auth_extended.py` |
| 4 | 项目管理 CRUD | DONE | `api/routes/project.py`、`ProjectRepository` | `/projects*` | `projects` | `tests/api/test_project*.py` |
| 5 | 项目统计与阶段推导 | DONE | `project.py#L226-L260` | `GET /projects/stats` | `requirements`、`test_cases` | 同上 |
| 6 | 项目删除级联 | PARTIAL | `project.py` DELETE（显式保留关联） | `DELETE /projects/{id}` | 无 FK | 无级联测试 |
| 7 | 文档上传（PDF/Word/MD） | DONE | `workflow_service.py#L245-L275`、`utils/document_parser` | `POST /workflow/upload` | `workflow_analyses` | `tests/api/test_workflow*.py` |
| 8 | UI 原型图视觉解析 | DONE（未联调） | `langchain_client.py#L85-L127`、`workflow_service._ingest_images` | 同上传 | 文件 + analysis | 无真实 Key 验证 |
| 9 | 线性脑图生成 | DONE | `workflow_service.py#L127-L243`、`#L343-L356` | `POST /workflow/analyze/{id}/mindmap` | `workflow_mind_maps` | `tests/api/test_workflow*.py` |
| 10 | 脑图编辑/自动保存 | DONE | `MindMapView.vue#L259-L335` | `PUT /workflow/mindmap` | `workflow_mind_maps` | 无前端测试 |
| 11 | 脑图版本快照/恢复 | PARTIAL | `workflow_service.py#L379-L470` | `GET /workflow/mindmap/versions*` | `mindmap_versions` | `tests/api/test_mindmap_versions.py` |
| 12 | 业务树/渲染树分离 | DONE | `MindMapView.buildBusinessStructure` 单独提交 `structure`（text+稳定 node_id），`map_data` 保留展示结构；缺失 ID 按树路径派生 | `PUT /workflow/mindmap` | `mindmap_versions.structure` | `tests/api/test_mindmap_structure.py` |
| 13 | 脑图 PoC | DONE | `routes/mindmap_poc.py`、`MindMapPoc.vue` | `/mindmaps/poc/*` | `mindmap_versions`（固定 poc-map） | `tests/api/test_mindmap_poc.py` |
| 14 | LangGraph 工作流 | DONE（11/11 节点） | `orchestrator/graph/*`；任务查询/确认/取消校验 owner | `/workflow/graph/*` | checkpointer + workflow 表 | `tests/integration/test_graph_workflow.py`、`test_user_isolation.py` |
| 15 | 人工审核中断/恢复 | DONE | `nodes.py#L145-L171`、`service.py#L54-L107` | `interrupt` / `Command(resume)` | `graph_checkpoints.db` | 同上 |
| 16 | 需求事实抽取 | DONE | `nodes.analyze_requirements` + `WorkflowService.analyze_requirement_facts`（LLM 抽取，失败降级确定性事实） | 图中节点 | `workflow_analyses.requirement_analysis` | `test_function_hierarchy.py`、`test_graph_workflow.py` |
| 17 | 功能层级分析 | DONE | `nodes.build_function_hierarchy` / `analyze_function_hierarchy`，层级进入规划并落库 | 图中节点 | `workflow_analyses.function_hierarchy` | `tests/unit/test_function_hierarchy.py` |
| 18 | 测试方法选择 | DONE（规则） | `test_method_engine.py`、`test_planning_service.py#L60-L127` | LangGraph P6 | 内存 | `tests/unit/test_test_planning.py` |
| 19 | 动态用例数量规划 | DONE | `test_planning_service.py#L85-L127` | LangGraph P6 | 内存 | 同上 |
| 20 | 分批生成用例 | DONE | `nodes.py#L393-L445` | LangGraph P7 | `workflow_test_cases` | `test_graph_workflow.py` |
| 21 | 用例质量校验 | DONE（结构 + 需求一致性） | `nodes.validate_generated_cases`、`test_planning_service.validate_cases`；结构 6 项之外用 `utils/requirement_facts` 核对参数与实体：锚点覆盖、未锚定参数、虚构实体，输出 `fidelity` 与 `quality_gate` | LangGraph P8 | graph state（checkpoint 内） | `tests/unit/test_test_planning.py`、`tests/unit/test_requirement_facts.py` |
| 22 | 定向补生成 | PARTIAL（1 轮、仅缺失点） | `nodes.py#L466-L499` | LangGraph P9 | — | 集成测试 |
| 23 | 用例落库（V2 字段） | DONE | `services/testcase_persistence.py` 统一写入 `test_cases`（含追溯字段）；线性与 LangGraph 共用 | P10 / `workflow_service._replace_testcases` | `test_cases` | `test_p03_unified_cases.py`、`test_graph_workflow.py` |
| 24 | 用例编号唯一性 | DONE | `testcase_persistence` 批次内重复编号自动改号；`test_id = 分析尾号-case_no` 跨分析唯一 | 生成/落库 | `test_cases.case_no/test_id` | `test_p03_unified_cases.py`、`test_p14_idempotent_cases.py` |
| 25 | 生成幂等 | DONE | `persist_results` 按 `analysis_id+user_id` 替换写入；重复执行不产生重复用例 | P4-5 | `test_cases` | `test_p14_idempotent_cases.py` |
| 26 | 无效用例过滤 | DONE | 校验报告中的问题用例不落库，全部无效时任务标记 failed | P4-3/P4-5 | — | `test_p14_idempotent_cases.py` |
| 25 | 用例库查询/编辑/删除 | DONE | `api/routes/testcases.py#L618-L1770`；AI 生成直写同表并自动出现在列表；旧 `/testcases` 接口已补 user_id 隔离 | `/testcases/library*` | `test_cases` | `tests/api/test_testcases*.py`、`test_p03_unified_cases.py` |
| 26 | 用例回收站/批量/审计历史 | DONE | `testcases.py#L1056-L1690` | `/testcases/library/*` | `test_cases`、`test_case_audits` | 同上 |
| 27 | 用例与测试点追溯（页面） | DONE | 生成用例直写 `test_cases`，列表/详情返回 `case_no/test_point_id/mindmap_version_id/generation_task_id/source_refs` | TestCasesView | `test_cases` | `test_p03_unified_cases.py` |
| 28 | 工作流用例查询/编辑 | DONE（隐藏入口） | `workflow_cases.py` 改为读写 `test_cases`，字段与主用例库一致 | `/workflow/cases*` | `test_cases` | `tests/api/test_workflow_cases.py` |
| 29 | 用例套件/执行记录 | PARTIAL | `testcases.py` suite/run API；套件列表/统计按 user_id 过滤；页面 `Suites.vue`/`TestRuns.vue` 为孤儿 | `/testcases/suites`、`/runs` | `test_suites`、`test_runs`、`test_case_executions` | `tests/api/test_testcases.py` |
| 30 | 测试执行结果记录 | PARTIAL | 旧表 `test_result` 可改；无执行引擎 | `PUT /testcases/library/{id}` | `test_cases.test_result` | 无 |
| 31 | 旧用例 CRUD（testcase.py） | NOT_CONNECTED | `api/routes/testcase.py` 未注册 | 不可达 | `test_cases` | 无 |
| 32 | 需求 API | DONE（已补齐隔离） | `api/routes/requirement.py` 全部接口带 user_id 过滤；更新禁止改写归属 | `/requirements*` | `requirements` | `tests/api/test_user_isolation.py` |
| 33 | BUG 关联 | NOT_CONNECTED（已补隔离） | `bug.py` 全部接口带 user_id 过滤；correlate 的需求与历史 BUG 均限本人 | `/bugs*` | `bugs` | `test_user_isolation.py` |
| 34 | 变更检测 | NOT_CONNECTED | `change.py`、`ChangeDetectionAgent` | `/changes*` | `requirements/changes` | `tests/api/test_change*.py` |
| 35 | UI 测试生成 | NOT_CONNECTED | `ui_test.py`、`UITestGeneratorAgent` | `/ui-tests/generate` | 不落库 | 无 |
| 36 | 综合用例生成（旧编排器） | NOT_CONNECTED | `comprehensive_testcases.py`、`MainOrchestrator` | `/testcases/generate` | 不落库 | `tests/api/test_comprehensive*.py` |
| 37 | 深度分析迭代 | NOT_CONNECTED | `deep_analysis.py`、`iteration_service.py` | `/deep-analysis/*` | 内存 + 部分实体 | 无 |
| 38 | 用户模型配置管理 | DONE | `llm.py`、`llm_provider_service.py` | `/llm/providers*` | `llm_provider_configs` | `tests/api/test_llm*.py` |
| 39 | 模型连接测试 | DONE | `llm_provider_service.py#L268-L299` | `POST /llm/providers/{id}/test` | — | 同上 |
| 40 | 用户模型注入（线性工作流） | DONE | `workflow_service.py#L40-L42`、`langchain_client.py#L424-L465` | 上传/脑图/用例生成 | — | 无注入测试 |
| 41 | 用户模型注入（LangGraph） | DONE | `nodes.py` 生成/补生成节点绑定 `state.user_id`；`get_llm_client` 读取上下文 | P7/P9 | — | `tests/unit/test_llm_user_context.py` |
| 42 | 用户模型注入（Agent） | DONE | 中间件为每个请求绑定 LLM 用户上下文，Agent 初始化自动使用用户模型 | 所有 Agent | — | `tests/api/test_llm_user_context_api.py` |
| 43 | Agent 统一执行框架 | PARTIAL | `base_agent.py#L219-L331`（UI Agent 例外） | — | — | `tests/agents/*` |
| 44 | Prompt 管理 | PARTIAL | Prompt 硬编码于 `integrations/llm/prompts.py`；`config/prompts.yaml` 未引用 | — | — | `tests/unit/test_prompts*.py` |
| 45 | 结构化输出校验 | NOT_IMPLEMENTED | 多 Agent `json.loads` 直解 | — | — | — |
| 46 | 前端页面覆盖 i18n | DONE | 全部页面接入 i18n；新增 `login./profile./caseDetail./workflow./mindmapEditor.` 键；模板层无硬编码中文 | 全部视图 | — | `i18n.spec.ts` + build 通过 |
| 47 | 前端统一请求层 | PARTIAL | `http.ts` 完整；Login 用原生 fetch | — | — | 无 |
| 48 | GenerateTest 生成页 | REMOVED | Mock 页与 `/generate/*` 路由已删除（P2-2） | — | — | 构建通过 |
| 49 | Guide 页面 | UI_ONLY | `GuideView.vue` | `/guide` | — | — |
| 50 | SSE 推送 | NOT_CONNECTED | `api/sse_stream.py` | 无路由引用 | 内存 | 无 |
| 51 | Redis 缓存 | DONE（已合并为一套） | 仅保留 `utils/redis_cache.py`；`services/redis_cache.py` 已删除，用例库缓存失效改用 `get_redis().delete_pattern` | 多服务引用 | Redis（可选，不可用时降级内存） | 全量 pytest 通过 |
| 52 | Alembic 迁移 | DONE | `migrations/versions/*` | 启动自动升级 | 全表 | 临时库实测成功 |
| 53 | 后端测试基线 | DONE | `tests/` 43 文件 316 个测试函数（口径见 `docs/_baseline.json`） | `pytest` | — | **330 passed / 0 failed**（2026-12-04 实测，约 120s；含 DeepSeek 真实模型全链路冒烟通过） |
| 54 | 前端构建/单测/Lint | DONE | `frontend/` | `npm run build/test` | — | 40 通过（新增 http/store/脑图适配器）/ eslint 0 / build 成功 |
| 55 | E2E UI 冒烟 | UNVERIFIED | `tools/e2e/ui_smoke.py` | — | — | 未执行 |
| 56 | Docker 一键部署 | PARTIAL（配置已对齐，未实机验证） | `docker-compose.yml` 收敛为 api+db+redis；`psycopg2-binary` 已补；env 统一 `LLM_*`；生产环境默认 SECRET_KEY 拒绝启动 | — | — | YAML 解析通过；容器启动 UNVERIFIED（本机无 Docker） |
| 57 | 异步任务（Celery） | NOT_IMPLEMENTED | 无 `tasks` 模块与依赖；已从 compose 移除引用 | — | — | — |
| 58 | 死路由清理 | DONE | `api/routes/testcase.py` 已删除；change/ui_test/comprehensive/deep_analysis/mindmap_poc 路由与文件已下线 | `api/main.py` | — | `tests/api` 187 passed |
| 59 | 孤儿页面清理 | DONE | 删除 7 个未路由页面、旧 `components/MindMapEditor.vue`、3 个孤儿 API 模块 | `routes.ts` | — | build 通过；`vitest 28 passed` |
| 60 | 旧编排器下线 | DONE | 删除 `orchestrator/main_orchestrator.py`、`orchestrator/workflow_state.py`、`core/state_graph.py` 及旧测试；`api/main.py` 移除 `/api/v1/workflows` 注册 | 全站 | — | `test_api.py` 改为 `/workflow/graph/*`；全量 pytest 276 passed / 1 skipped（`orchestrator/api/routes/` 残留空目录，见 `PROJECT_STRUCTURE.md` 第八节） |
| 61 | SOURCE_EXTRACT 清理 | DONE | 删除审计期源码快照 376 个文件（git 未跟踪，已入回收站） | — | — | 目录内文件数归零（仅余空目录） |
| 62 | 导航收敛 | DONE | 删除 GenerateTest/WorkflowCases/TestVerification 页面与路由；MindMapReview 进入工作区菜单「需求转用例」，生成后跳 `/testcases` | `router/routes.ts`、`layouts/SidebarNav.vue` | — | vitest 28 passed；`vue-tsc + vite build` 成功 |
| 63 | SSRF 防护 | DONE | Base URL 保存与连接测试前校验，拒绝内网/本机/保留地址；`ALLOW_PRIVATE_LLM_ENDPOINTS` 控制本地 Ollama 放行 | `utils/network_guard.py`、`services/llm_provider_service.py` | — | 新增 URL 校验单测 |
| 64 | 生产密钥与部署口令 | DONE | `ENVIRONMENT=production` 时强校验 SECRET_KEY；部署/初始化脚本改为环境变量注入；删除明文口令脚本 `check_pw.py` | `config/settings.py`、`api/main.py`、`deploy/*`、`scripts/*` | — | 新增密钥校验单测 |
| 65 | 生产镜像依赖 | DONE | Dockerfile 生产镜像不再安装 `requirements-dev.txt` | `Dockerfile` | — | 静态审阅 |
| 66 | 迁移多副本竞争 | DONE | `upgrade_database` 增加互斥锁（SQLite 锁文件 / PostgreSQL advisory lock）；新增 `AUTO_MIGRATE_ON_STARTUP` | `data/schema.py`、`api/main.py` | — | 新增迁移锁单测 |
| 67 | 测试补齐（P2-4） | DONE | 新增鉴权中间件 5 条、模型配置安全 7 条、前端 http/store/脑图适配器 12 条；`pytest.ini` 增加 `--cov-fail-under=45` | `tests/api/*`、`frontend/src/__tests__/*` | — | 后端 228 passed / 覆盖率 45%；前端 40 passed；build 成功 |
| 68 | CI/CD（P3-6） | DONE | GitHub Actions 三 job（backend 测试+覆盖率、frontend 测试+构建、SQLite/PostgreSQL 迁移双跑）；本地 `scripts/ci_check.ps1` 一键校验 | `.github/workflows/ci.yml`、`scripts/ci_check.ps1` | — | YAML 解析通过；本地脚本全流程通过 |
| 69 | Prompt 治理（P3-3） | DONE | `PromptManager` 支持 YAML 覆盖、版本号、异常回退、reload；导出脚本生成 `config/prompts.yaml`（2026-12-03 随变更检测下线由 10 个模板收敛为 9 个）；新增 `PROMPTS_ENABLED/PROMPTS_FILE` | `integrations/llm/prompts.py`、`config/prompts.yaml`、`scripts/export_prompts.py` | — | 新增 7 条单测；全量 pytest 通过 |
| 70 | 结构化输出（P3-4） | DONE | 新增 JSON 提取 + Pydantic 校验 + 修复重试工具；定义 GeneratedCase/CaseList；LangGraph 用例生成接入 | `utils/structured_output.py`、`orchestrator/graph/schemas.py`、`orchestrator/graph/nodes.py` | — | 新增 8 条单测；全量 pytest 通过 |
| 71 | 任务级模型路由（P3-5） | DONE | 新增 `LLM_TASK_MODELS` JSON 映射与 `get_llm_client(task=...)`；按 (用户, 任务) 缓存；接入 4 个调用点 | `config/settings.py`、`integrations/llm/langchain_client.py`、`agents/*` | — | 新增 6 条单测；全量 pytest 通过 |
| 72 | 执行闭环阶段 1（P3-1） | DONE | 运行/执行接口补齐鉴权与用户隔离；创建批次写入 user_id；结果回填自动聚合统计；新增批次结束接口结算耗时 | `api/routes/testcases.py`、`data/repositories/testcase_repository.py` | — | 新增 4 条接口测试；全量 pytest 通过 |
| 73 | 用例版本管理（P3-2） | DONE | 新增快照表与迁移；创建/更新/软删自动记录；版本列表、快照查询、按版本回滚接口 | `data/entities/testcase_entity.py`、`migrations/versions/p8_case_versions.py`、`services/testcase_version_service.py`、`api/routes/testcases.py` | — | 新增 5 条接口测试；全量 pytest 通过 |
| 74 | 执行闭环阶段 2（P3-1） | DONE | 新增 `GET /testcases/runs/{run_id}` 详情接口（执行明细 + 用户隔离）；前端新增「测试执行」页（批次列表/新建/详情抽屉/录入结果/结束批次）；`runApi`/`suiteApi`/类型对齐后端契约 | `api/routes/testcases.py`、`frontend/src/views/TestRunsView.vue`、`frontend/src/api/testcase.ts`、`frontend/src/types/index.ts`、`frontend/src/router/routes.ts`、`frontend/src/layouts/SidebarNav.vue` | — | 后端 260 passed / 1 skipped；前端 40 passed；`npm run build` 成功 |
| 75 | 执行闭环阶段 3（P3-1） | DONE | 新增 `POST /testcases/runs/{run_id}/import-junit`：JUnit XML 解析、`classname`/`name` 严格匹配 `test_id`、未匹配清单回报、同批次重复用例覆盖、5MB 上限与 DTD/ENTITY 拦截；前端批次详情支持导入 JUnit 并展示匹配摘要，批次列表与执行明细支持 CSV 导出 | `services/test_run_service.py`、`api/routes/testcases.py`、`frontend/src/views/TestRunsView.vue`、`frontend/src/api/testcase.ts`、`frontend/src/utils/csv.ts`、`frontend/src/types/index.ts` | — | 新增 7 条接口测试；全量 267 passed / 1 skipped，覆盖率 47.81%；前端 40 passed；`npm run build` 成功 |
| 76 | 版本管理前端 UI（P3-2） | DONE | 用例详情页新增「版本历史」区块：版本/动作/操作人/时间列表、快照查看抽屉、任意两版本对比（支持历史版本 vs 当前用例）、回滚二次确认；新增 `versionDiff` 工具与 `testcaseApi.listVersions/getVersion/rollbackVersion` | `frontend/src/views/TestCaseDetail.vue`、`frontend/src/utils/versionDiff.ts`、`frontend/src/api/testcase.ts`、`frontend/src/types/index.ts`、`frontend/src/i18n/*` | — | 新增 9 条单测；前端 49 passed；`npm run build` 成功；后端版本接口 5 条回归通过 |
| 77 | 用户级任务模型（P3-5） | DONE | 新增 `user_llm_task_models` 表与幂等迁移 `p9_user_task_models`；`LLMTaskModelService` 校验白名单（analysis/generation/vision）并支持空值清除、未提交键保留；新增 `GET/PUT /api/v1/llm/task-models`；客户端优先级改为 用户任务模型 > 全局 `LLM_TASK_MODELS` > 用户默认模型，缓存签名纳入任务映射；前端模型管理页新增「任务模型」卡片 | `data/entities/llm_provider_entity.py`、`migrations/versions/p9_user_task_models.py`、`services/llm_task_model_service.py`、`services/llm_config_resolver.py`、`integrations/llm/langchain_client.py`、`api/routes/llm.py`、`frontend/src/views/ProviderView.vue`、`frontend/src/api/llm.ts`、`frontend/src/utils/taskModels.ts` | — | 新增 6 条接口测试 + 4 条单测；全量 276 passed / 1 skipped，覆盖率 48.17%；前端 53 passed；`npm run build` 成功；迁移 SQLite 双次执行幂等 |
| 78 | E2E smoke 接入（P3-6） | DONE | 新增 `@playwright/test` 与 `playwright.config.ts`（webServer 自动拉起 uvicorn + vite preview，环境变量覆盖代理目标）；`scripts/seed_e2e_user.py` 幂等种子用户；`frontend/e2e/smoke.spec.ts` 通过 `/auth/login` 取 token 注入 localStorage，做四个页面只读断言（无运行时错误）；CI 新增 `e2e` job；新增 `scripts/e2e_smoke.ps1` | `frontend/playwright.config.ts`、`frontend/e2e/smoke.spec.ts`、`frontend/package.json`、`frontend/vite.config.ts`、`scripts/seed_e2e_user.py`、`scripts/e2e_smoke.ps1`、`.github/workflows/ci.yml`、`.gitignore` | — | 本地 E2E 4 条仅读用例通过；顺带修复执行页 `page_size=200` 触发后端 422 的契约不一致 |
| 79 | LLM 客户端调用兼容（真实缺陷） | DONE | `LLMClient.chat()` 使用 `self.llm(messages)` 调用模型实例；`langchain-core 1.7.7` 已移除模型实例的 `__call__`，报 `'ChatOpenAI' object is not callable`。**该函数是所有文本 LLM 调用的唯一入口**（脑图、测试点、用例生成），即配了真实 Key 也必然失败 | `integrations/llm/langchain_client.py` | — | 改为 `invoke`；桩服务链路复测通过 |
| 80 | 脑图版本写入主键冲突（真实缺陷） | DONE | `persist_mindmap_version` 构造 `MindMapVersionEntity(id=uuid.uuid4().hex, ...)`，但实体 `id` 为 `Integer autoincrement`，插入报 `datatype mismatch`，脑图版本无法落库 | `orchestrator/graph/nodes.py` | `mindmap_versions` | 去掉显式 `id`，交由自增；全量链路复测通过 |
| 81 | 脑图子节点丢失（真实缺陷） | DONE | `_build_mindmap_from_llm()` 先调 `_normalize_node()` 归一化，而 `_normalize_node` 不复制 `children`，随后又从归一化结果取 children → 永远只剩根节点，测试点为 0、用例为 0（模型输出正确也无法生成） | `services/workflow_service.py` | `mind_maps` / `workflow_mind_maps` | 归一化保留原 children 再递归；链路复测有测试点产出 |
| 82 | 端到端冒烟脚本 | PARTIAL | 新增 `scripts/smoke_real.py`：独立临时库 → 起真实服务 → 注册用户 → 配置用户模型 → 跑完整 LangGraph → 人工确认 → 校验用例落库；配套 `scripts/stub_openai_server.py` 与 `scripts/smoke_requirement.md` | `scripts/smoke_real.py`、`scripts/stub_openai_server.py`、`scripts/smoke_requirement.md` | 临时 SQLite | 桩模型全链路通过（发现并修复 79–81）；**真实 Key 未验证** |
| 83 | BUG 关联异常用例构造失败（真实缺陷） | DONE | `_generate_exception_test_cases()` 三处 `TestCase(...)` 均未传必填 `test_id`，只要需求带 `exception_scenarios`，整条 BUG 关联就抛 `ValidationError` 并被外层吞成"BUG关联失败"；原单测把该方法整体 mock 掉，因此从未暴露 | `agents/bug/bug_correlator_agent.py`、`tests/agents/test_agents.py` | — | 补 `EXC-xxx` 编号；新增 1 条走真实构造的回归测试；`scripts/smoke_bug_correlate.py` 实测异常用例 2 条 |
| 84 | 变更检测模块下线 | REMOVED | `agents/change`、`services/change_service.py` 从未接入路由与工作流；打 tag `archive/change-detection-v1` 后删除，清理 4 处引用；**残留已在第 88 项一并清除** | `agents/change/*`、`services/change_service.py`、`services/__init__.py`、`api/deps.py`、`api/models.py` | — | 全量 pytest 通过 |
| 85 | BUG 关联接入用例生成页 | DONE | 后端此前只有 `/bugs/correlate` 接口、前端零入口；`BugCorrelateRequest` 增 `analysis_id` 兜底（主流程只落 `workflow_analyses` 不建 `requirements`）；前端新增 `bugs.ts` 与 `BugCorrelationCard.vue`，嵌入用例页 AI 生成抽屉 | `api/models.py`、`api/routes/bug.py`、`frontend/src/api/bugs.ts`、`frontend/src/components/BugCorrelationCard.vue`、`frontend/src/views/TestCasesView.vue`、`frontend/src/i18n/*` | `workflow_analyses` | 新增 4 条接口测试；`vue-tsc` 通过；前端 53 passed |
| 86 | 文档漂移治理 | DONE | 新建 `scripts/gen_project_facts.py`（事实统计 → `docs/_baseline.json` → 渲染 GENERATED 区块，幂等）与 `scripts/check_doc_drift.py`（基线过期 / 区块被手改 / 路径不存在三类校验，负向用例已验证）；重写 `PROJECT_STRUCTURE.md`、订正 `ARCHITECTURE_AND_CALL_CHAIN.md`；`.gitignore` 解除 `docs/` 整目录忽略（39 份文档此前从未入库）；CI 新增 `docs-drift` job | `scripts/gen_project_facts.py`、`scripts/check_doc_drift.py`、`PROJECT_STRUCTURE.md`、`README.md`、`docs/*`、`.gitignore`、`.github/workflows/ci.yml` | — | `check_doc_drift.py` 退出码 0（校验 3 份文档、141 处路径） |
| 87 | 根目录遗留文件清理 | DONE | 删除根目录 8 个 `test_*.py` + `conftest.py` + `demo.py` + `query`；删除前核实根 conftest 的 10 个 fixture 在 `tests/` 下零引用 | 仓库根目录 | — | 回归 pytest 通过 |
| 88 | 变更检测残留清除 | REMOVED | 第 84 项删模块后仍留 4 处残骸，本轮一并清除：`RequirementService.compare_requirements`（孤儿方法，0 调用）、`config/prompts.yaml#change_detection`、`integrations/llm/prompts.py` 的内置模板注册、`ChainFactory.create_change_detection_chain` 及 `get_or_create_chain` 分支；模板由 10 → 9，`config/prompts.yaml` 由 `export_prompts.py` 重新生成 | `services/requirement_service.py`、`integrations/llm/prompts.py`、`integrations/llm/chains.py`、`config/prompts.yaml`、`tests/unit/test_prompt_manager.py` | — | `test_prompt_manager.py` 7 passed（断言由魔法数字 `>=10` 改为显式模板名集合） |
| 89 | scripts/ 与空壳目录清理 | DONE | 删除 28 个一次性脚本（调试 `check_pw2/check_user/debug_pw/debug_test`、手工验证 `comprehensive_test/self_test/test_validators/test_registration/test_renumber/test_login_redis/verify_all_tables/verify_sort_stability`、已被 Alembic 取代的 `migrate_round3~6/migrate_*.py` 与 `init_db*.sql`、一次性运维 `reset_user/update_user_password/cleanup_test_data/init_users/init_database`）；本地另有 2 个未入库且含明文凭据的 `ecs_deploy.py`/`ecs_upload_deploy.py` 一并删除。scripts/ 由 42 → 15 个文件。删除 17 个空壳目录 + 整个 `SOURCE_EXTRACT/`（68 个空目录、0 文件）+ `logs/pwtmp`（pip 构建临时产物 83MB/582 文件） | `scripts/*`、`SOURCE_EXTRACT/`、`agents/{bug_correlator,requirement_parser,test_generator/test_methods}`、`api/v1`、`core/{repositories,schemas}`、`integrations/{database,notification,test_platform,vector_db}`、`data/{bugs,requirements,testcases,vector_index}`、`tests/e2e` | — | 删除前逐个确认零引用（仅自身 docstring 或历史审计文档提及）；全量 pytest 通过；`check_doc_drift.py` 退出码 0 |
| 90 | 跨租户模型配置串号（真实缺陷） | DONE | `BugService`/`RequirementService`/`TestCaseService` 都是模块级单例，而 Agent 在 `__init__` 里 `self._llm_client = get_llm_client()` 把客户端永久捕获 → **首个请求用户的模型配置（model/base_url/api_key）被后续所有用户复用**。实测探针：用户 B 的请求拿到 `model-userA`。改为 `_llm_client` property 按调用时解析，服务单例可继续保留（每次 LLM 调用多一次 `resolve_user_llm_settings` 查询，相对模型延迟可忽略） | `agents/bug/bug_correlator_agent.py`（BugCorrelatorAgent + BugAnalyzerAgent）、`agents/requirement/requirement_parser_agent.py`、`agents/requirement/deep_analyzer_agent.py`、`agents/testcase/test_generator_agent.py` | — | 新增 `test_singleton_service_does_not_leak_first_user_model`，负向验证：临时还原修复前代码该用例即失败；修复后 A/B 各自拿到自己的模型。**首版改法把 `_prompt_manager` 赋值挤进了 property 的 `return` 之后，全量 pytest 仍 280 passed 全绿，是桩模型冒烟报 `object has no attribute '_prompt_manager'` 才发现——随后补 5 条 Agent 构造回归测试**（见 91） |
| 91 | 测试套件假失败治理 | DONE | 三处非产品缺陷导致全量必现 1 failed：①`tests/api/conftest.py` teardown 只捕 `PermissionError`，沙箱/Windows 删除被拦抛 `OSError`；②`test_llm_user_context_api.py` 依赖 `_bug_service` 首次构造，全量顺序下被前面用例抢先构造而假失败；③该用例的断言前提（"Agent 初始化即调用 get_llm_client"）在第 90 项修复后不再成立，改为在请求处理函数内断言上下文已绑定 | `tests/api/conftest.py`、`tests/api/test_llm_user_context_api.py`、`tests/unit/test_llm_user_context.py` | — | 全量 **285 passed / 1 skipped / 0 failed**（本项目首次干净全绿）；另新增 5 条 Agent 构造回归防止再退回 init 捕获 |
| 92 | 真实模型全链路冒烟（DeepSeek） | DONE | 用真实 Key 跑通「需求文本 → 解析 → 测试点脑图 → 人工确认 → 规划 → 批量生成 → 质量校验 → 落库」：脑图 31 节点、15 个测试点、规划 99 条、实际生成 44 条、覆盖率 1.0、0 无效 0 重复。**这一步暴露了 93–96 四个缺陷，全部是桩模型掩盖的** | `scripts/smoke_real.py` | DeepSeek `deepseek-flash`（`https://api.deepseek.com/v1`） | 退出码 0；用例标题/步骤/预期均为真实业务内容 |
| 93 | 分析记录测试点键名不一致（真实缺陷） | DONE | `WorkflowAnalysisEntity.to_dict()` 输出 `test_points_data`，而 `build_mindmap()` 与 `analyze_requirement_facts()` 读 `analysis.get("test_points")` → 恒为 None → 静默退化成空列表。表现：真实模型下脑图只剩根节点（`total_nodes=1`）、根标签退化为默认 `source_name`「需求文本」、确认后直接 `needs_user_input` | `services/workflow_service.py` | — | 新增 `_analysis_test_points()` 统一读取；`tests/unit/test_workflow_analysis_test_points.py` 6 条，负向验证：还原旧代码即失败 |
| 94 | 脑图节点正文字段读错（真实缺陷） | DONE | 脑图节点字段是 `label`（`_normalize_node` 与前端编辑器一致），但 `collect_test_points()` / `build_function_hierarchy()` 读 `text` → 所有测试点文本为空 → 生成阶段产出「【阻塞】<node_id>：测试点描述为空导致无法生成业务用例」占位用例，且字段齐全能通过完整性校验 | `services/test_planning_service.py`、`orchestrator/graph/nodes.py` | — | 新增 `node_text()`（`text` → `label` → `description` 兜底）；补 3 条用真实 `label` 结构的测试（原测试全用 `text`，故一直未暴露） |
| 95 | 用例落库参数丢失（真实缺陷） | DONE | `_save_cases()` 签名无 `replace`，但 `persist_results` 调用传 `replace=True` → `TypeError: unexpected keyword argument 'replace'` → 落库必然失败、`status=failed`；函数体内还硬编码 `replace=False`，使「重新生成」无法清理旧用例 | `orchestrator/graph/nodes.py` | — | 补 `replace` 形参并透传；`tests/unit/test_graph_persist_cases.py` 4 条 |
| 96 | 冒烟脚本把占位用例判成 PASS | DONE | 原判定只看「用例数>0 且字段齐全」，占位用例（标题含【阻塞】）全部通过 → 缺陷 94 被误判为 PASS。补占位用例检测后再跑才暴露真实问题 | `scripts/smoke_real.py` | — | 新增拦截：任一用例标题含【阻塞】/「测试点描述为空」即失败 |
| 97 | 用例需求一致性校验（事实卡 + 闸门） | DONE | 真实冒烟暴露：131 条用例结构校验全通过（valid 131/131），但约 34% 与需求不符（主钟写成递增、GOAL 上限 99 写成 5、罚时 2:00 写成 20 秒、自造「球员甲」「5打3」等原文没有的实体）。根因是生成阶段只拿到抽象测试点、看不到原文，只能用通用体育产品先验补齐。新增 `utils/requirement_facts.py` 从原文抽「数字+单位/上限值/英文标识」成事实卡注入生成提示词，并审计锚点覆盖、未锚定参数、虚构实体，输出 `fidelity` 与 `quality_gate` | `utils/requirement_facts.py`、`orchestrator/graph/nodes.py`、`services/test_planning_service.py`、`scripts/smoke_real.py`、`tests/unit/test_requirement_facts.py` | `workflow_analyses.fact_sheet`（graph state） | 新增 14 条单测；实测同一需求：锚点覆盖 0.38→1.0、未锚定参数 18.3%→2.1%、虚构实体 10→0 |
| 98 | 逻辑反转类错误检测 | DONE | 事实卡只保证「数字对得上」，抓不到「参数全对但语义读反」——如 PRD「运行中或暂停时均可修正」被写成「运行中修正被禁止」、PRD「倒计时」被写成「递增」、PRD「SOG 达上限后仍可增加」被写成「计分被拒绝」。新增 `utils/logic_conflicts.py`：把需求切成带极性的条款，把用例预期切成断言，按「主体+动作+允许/禁止」比对极性，输出 `logic` 段并计入 `quality_gate`（`logic_conflict_ratio` 阈值 2%） | `utils/logic_conflicts.py`、`services/test_planning_service.py`、`scripts/smoke_real.py`、`tests/unit/test_logic_conflicts.py` | graph state | 新增 13 条单测；真实产物 192 条检出 5 条冲突（全真阳性，改正后归零）、131 条检出 6 条（全真阳性） |
| 99 | 同义/角色对调反转检测（synonym 通道） | DONE | 前三通道都依赖字面重合，用例把需求术语改写成同义/近义（主队→HOME、客队→AWAY）或把角色对调（主队↔客队）时失效。新增第四通道 synonym：从原文抽「对偶角色对」（主队在左、客队在右）与「中英同义表」（主队↔HOME，靠方位对齐），再用「角色归属绑定」（受罚方→优势方）检测角色对调反转 | `utils/logic_conflicts.py`、`tests/unit/test_logic_conflicts.py` | graph state | 新增 6 条单测；「客队受罚→主队优势」与「AWAY 受罚→HOME 优势」均检出，正确用例（主队受罚→客队优势）不误报；真实产物 0 新误报 |
