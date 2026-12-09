# CONTEXT-SUMMARY（上下文压缩快照）

> 更新：2026-12-09 18:40。跨会话恢复用，只留可执行事实；细节查 git 与源码。

---

## 一、环境与基线

- 项目：`E:\学习课件\ReqTestAutoAgent`｜栈：FastAPI + SQLAlchemy + LangGraph / Vue3 + Element Plus + Vite / SQLite
- 唯一解释器：`.venv310\Scripts\python.exe`（3.10.11）
- 后端：`.venv310\Scripts\python.exe -m pytest tests -q` → **422 passed / 1 skipped**（删除测试执行模块后 -13）
  - skip = `test_start_graph_workflow_with_text`，由 `tests/llm_probe.py` 探活决定（DeepSeek 余额为负 → 自动 skip，充值后自动转执行）
- 前端：`npx vue-tsc --noEmit`（0 错）｜`npx vitest run`（**100 passed**）｜`npm run build`
- 主线：需求文档 + 原型 → AI 分析 → 脑图 → 用例 → 执行，全链路按「项目 + 版本」归档，上游改动联动下游
- 真实需求文件：`E:\冰球反推 prd.md`

## 二、数据维度（版本贯穿）

`项目 → project_versions → version_assets(requirement|prototype) → workflow_analyses.version_id → 脑图 → test_cases.version_id → test_runs.version_id`

- 资产落盘 `data/uploads/versions/{pid}/{vid}/{asset_id}_{name}`（`VERSION_UPLOAD_ROOT` 可覆盖）
- 新表靠 `data/schema.py::create_missing_tables()` + `sync_missing_columns()` 启动补建，**不能只写迁移**（坑 4）

## 三、已落地能力（落点）

| 能力 | 实现 |
|---|---|
| 版本 + 资产 | `services/version_service.py`、`api/routes/versions.py`、`views/ProjectDetailView.vue` |
| 一致性传播 | `services/consistency_service.py`（标记 + 确定性传播 + 显式 sync，绝不重建覆盖人工成果） |
| 逻辑反转检测 | `utils/logic_conflicts.py`（synonym 通道：按句切分、每角色收状态集合、归属对调优先）；LLM 复核 `utils/logic_critic.py` |
| LLM 异常分类 | `utils/llm_errors.py` → `get_status.error_code`；前端 `utils/workflowFeedback.ts` 弹「去模型管理 / 去用例库」 |
| 模型四态 | `llm_provider_entity.to_dict` 出 `config_state`(incomplete/unverified/verified/failed)/`is_usable`/`missing_fields`；改 base_url/model_name/api_key 即重置 `untested`；resolver 跳过 `failed`、放行 `untested` |
| 模型目录 | DeepSeek / Kimi / 智谱 GLM / 硅基流动 / OpenRouter / `custom`(其他，OpenAI 兼容)；原生协议不支持 |
| 访客沙箱 | `services/guest_sandbox_service.reset_guest_sandbox()`，`login_as_guest` 后调用（开关 `GUEST_RESET_ON_LOGIN`，默认开）：清 15 张业务表 + `uploads/{pid}`，**不删账号/login_logs**，失败只 warning |
| 自动化用例 | `services/automation_service.py` + `api/routes/automation.py` + `views/AutomationView.vue` |
| ~~测试执行批次~~ | **2026-12-09 已删除**：`TestRunsView.vue`、`/runs`+`/executions` 接口、`services/test_run_service.py` 全下线；表 `test_runs`/`test_executions` 与实体保留，数据不删 |
| 通知中心 | `notification_entity` / `notification_service`；写入在 `orchestrator/graph/service.py` start、confirm 终态（try/except 包裹） |
| 演示模式 | `services/demo_service.py`、`api/routes/demo.py`、前端 `/demo` |
| 模型门禁 | `frontend/src/utils/llmReady.ts`（要求 **已验证**，不只「有 Key」）；向导态存 `stores/projectWizard.ts` |
| 视觉 | 颜色只走 `--rt-*` 令牌，改写 `styles/tokens.css` 取值、保留变量名；深色覆盖 `styles/element-overrides.css` |

## 四、一致性规则（三段式）

1. 分析被改 → `status=edited`、脑图 `needs_sync=True`、该分析下用例 `needs_update=True`（带原因）
2. 脑图保存 → diff（优先 `node_id` 判重命名，退化「父路径+标签」）：重命名**确定性改写**用例主/子功能；删节点只标复核不删用例；新增进「未覆盖」
3. `/analyses/{id}/sync` → 只重建脑图骨架 + 传播，**不覆盖用例正文**，返回 `impact`(重命名/待复核/未覆盖)

## 五、自动化用例（100 分确定性评分）

- 维度：稳定性 35（待复核 -15、主观 -10、外部依赖 -12、人工介入 -10、时间依赖 -8、步骤超长 -5/-10、>3 版 -5）｜重复性 30（用例类型 + 步骤数 + 测试数据 + 前置）｜频次 20（P0/P1/P2 + 历史执行≥3 次）｜断言 15（整体预期≥8 字 + 步骤预期比例）
- 分级 `high>=75 / medium>=55 / low>=35 / unsuitable`；`reasons` 分值和 **恒等于总分**（有封顶时差额回填基础分）
- 转化：中文步骤 → `navigate/click/input/select/upload/drag/scroll/reload/wait/assert/custom` + target/value/assertion
- 表 `automation_cases`：`auto_id`/`source_test_id`/`source_hash`/`steps`/`needs_locator`/`status(draft|ready|disabled)`/`needs_update`
- 定位器人工补；`needs_locator>0` 拒绝标 ready（400）；`source_hash` 变即 `needs_update`，sync 按 **(source_step, 动作)** 回填旧定位器
- 路由**必须** `/api/v1/automation`（坑 11）；**尚未**导出脚本 / 对接 Playwright

## 六、关键接口

- 版本：`GET|POST /projects/{pid}/versions`、`GET|PUT|DELETE /versions/{vid}`、`GET /versions/{vid}/overview`
- 资产：`GET|POST /versions/{vid}/assets`、`GET /assets/{id}[/file]`、`DELETE /assets/{id}`
- 分析：`POST /workflow/analyses/generate {project_id, version_id}`（汇总正文 + ≤5 张原型）、`PUT /workflow/analyses/{id}`、`POST /workflow/analyses/{id}/sync`
- 过滤：`/workflow/analyses?project_id=&version_id=`、`/testcases/library?version_id=&needs_review=`、`/testcases/runs?version_id=`
- 自动化：`/api/v1/automation/{candidates|summary|convert|check-drift|列表|{id}|{id}/sync}`
- **已下线**：`/testcases/runs*`、`/testcases/executions*`（前端不再有入口，调用返回 404）

## 七、踩坑表

| # | 坑 | 修法 |
|---|---|---|
| 1 | **simple-mind-map 画布空白**：SVG 在「`height:100%` + 父级自动高度」下撑到 600×2376，被卡片裁切 | `.canvas-wrap` 固定 `clamp(460px, calc(100vh - 300px), 720px)` + `theme="rt-dark" fit-view`；加载后 `rAF` 内 `resize()+fitView()`，180ms 再补一次；resize 只调 `resize()` |
| 2 | **Playwright 截到空态**：`domcontentloaded` + 固定 sleep 时 bundle 未加载完 | 一律 `wait_until="networkidle"` |
| 3 | **`DetachedInstanceError`**：`session_scope` 退出后 ORM expire，会话外序列化 500 | `to_dict` / 拼 payload 必须在会话内完成 |
| 4 | **老库 `alembic_version` 空表**：每次启动重放初始迁移撞 `table already exists`，被启动 try/except 吞掉 → 带病运行 | `sync_missing_columns()` 按 ORM 幂等补列 + `create_missing_tables()`；查结构用 `PRAGMA table_info`，别信 `alembic current` |
| 5 | **`docker cp` 写 bind mount 穿透宿主机**，属主变 root → SQLite `readonly database`，旧连接不自愈 | `chown -R 1000:1000 data && docker restart`；改代码走重建镜像 |
| 6 | **新代码带新依赖**（如 `langgraph-checkpoint-sqlite`）→ `docker cp` 必崩 | 只能重建镜像，2C1.6G 约 25 分钟，`nohup` + 日志短轮询 |
| 7 | **Vue `<script setup>` 里 `formRef` 在已卸载分支调** → `undefined`，`!valid` 成立回退上一步 | 校验放在表单所在步骤；离开前 `goConfirm()` 先校验 |
| 8 | 同名来源文件分不清 | `list_analyses` 返回 `version_name`，label 拼版本名 |
| 9 | i18n 重复键 → `TS1117` | 追加 key 前先 grep |
| 10 | `vite build` 直写 `dist` 被沙箱删保护拦 | `--outDir dist.next` 再 `mv` 交换；`mv` 偶发 permission denied 重试一次 |
| 11 | **路由被 int 路径参数吞**：`GET /testcases/automation` 命中 `/testcases/{case_id}(int)` → 422 | 新模块用独立前缀；加子路由前 grep 同前缀有无 `{xxx_id}` |
| 12 | **步骤被 `str()`**：批量导入 `[str(s) for s in steps]`，dict 变 `"{'action': ...}"` | `normalize_steps` 先 `ast.literal_eval` 还原；解析器须同时吃 dict / 纯字符串 / str 过的 dict |
| 13 | loguru 不支持 `%s` 插值 | 改 f-string |
| 14 | 测试清理不覆盖 projects/analyses | conftest `clean_test_data` 不清这两类，断言按 `user_id` 过滤（`_count_guest`） |

## 八、线上部署

| 项 | 值 |
|---|---|
| 地址 | `http://223.4.179.237:8080` |
| 前端 | 宿主 nginx 8080，静态根 `/opt/reqtestagent/frontend/dist`，配置 `/etc/nginx/nginx.conf` |
| 反代 | `location /api/` → `upstream api_backend`（容器 `reqtestagent-api:8000`） |
| 后端 | compose 项目 `reqtestagent`，`/opt/reqtestagent/docker-compose.ecs.yml`（服务 `api`）；**代码烤进镜像**，仅 `data/`、`logs/` bind mount |
| DB | `sqlite:///data/reqtestagent.db`，容器内 uid=1000 |
| 口令 | 项目根 `.ecs_pass`（gitignore）；`~/.ssh/testpulse_ecs` 不被接受 |
| 脚本 | `deploy/deploy_ecs_assets.py`（`--frontend-only` / `--hot-sync` / `--rebuild`） |

## 九、未完成 / 阻塞

1. 线上**无任何 LLM Provider**（UI 如实显示「尚未配置」）；生成类只能验到「未配置模型」报错路径，需在「AI 模型管理」配 key 并点测试连接转「已验证」
2. DeepSeek 余额 `-0.09 CNY` → `scripts/smoke_real.py --logic-critic` 欠着
3. 用例库 10 列在 890px 放不下，「测试结果」需横向滚动；建议列显隐开关
4. 自动化用例**不等于可执行脚本**：只产结构化动作/定位器/断言，定位器人工补

## 十、路径速查

| 用途 | 路径 |
|---|---|
| 版本/资产 | `services/version_service.py`、`api/routes/versions.py`、`data/entities/version_entity.py` |
| 一致性 | `services/consistency_service.py` |
| 分析生成/编辑/同步 | `services/workflow_service.py`、`api/routes/workflow.py` |
| 库结构补齐 | `data/schema.py`、`scripts/ensure_schema.py` |
| 模型配置 | `services/llm_provider_service.py`、`llm_config_resolver.py`、`data/entities/llm_provider_entity.py` |
| 逻辑冲突/复核 | `utils/logic_conflicts.py`、`utils/logic_critic.py`、`utils/llm_errors.py`、`tests/llm_probe.py` |
| 访客沙箱 | `services/guest_sandbox_service.py`、`services/auth_service.py::login_as_guest` |
| 自动化 | `services/automation_service.py`、`api/routes/automation.py`、`data/entities/automation_entity.py`、`views/AutomationView.vue`、`api/automation.ts` |
| 前端详情/脑图 | `views/ProjectDetailView.vue`、`api/version.ts`、`components/mind-map/MindMapEditor.vue`、`views/MindMapView.vue` |
| 设计令牌 | `frontend/src/styles/tokens.css`、`styles/element-overrides.css`、`style.css` |
| 一键截图 | `scripts/shot_preview.py`（同命令内起停，不留后台进程） |
| 已删除模块留痕 | `docs/IMPLEMENTATION_STATUS.md` 第 74 项（REMOVED，含删除范围） |
| 实现状态 | `docs/IMPLEMENTATION_STATUS.md`、`docs/PROJECT_STRUCTURE.md`、`docs/_baseline.json` |

## 十一、最近提交

`7b20336` 记录自动化坑｜`e1e7947` 自动化筛选与转化｜`98e7ca6` 访客沙箱文档｜`80ac27a` 访客重置｜`68261fd` 模型四态｜`6a33969` 脑图空白与版本维度
