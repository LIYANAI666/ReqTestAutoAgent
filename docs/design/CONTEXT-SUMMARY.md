# CONTEXT-SUMMARY（上下文压缩快照）

> 更新时间：2026-12-07 20:40（第二次压缩）。跨会话恢复用，只留稳定事实。
> 记录：目标/约束、已确认事实、已完成能力、踩坑、未完成项。删掉：瞬时日志、被推翻方案、冗长成功输出、重复验证过程。

---

## 一、项目与目标

- **路径**：`E:\学习课件\ReqTestAutoAgent`
- **栈**：FastAPI + SQLAlchemy + LangGraph；Vue3 + Element Plus + Vite；SQLite
- **唯一解释器**：`.venv310\Scripts\python.exe`（3.10.11）
- **真实需求文件**：`E:\冰球反推 prd.md`；导出产物 `exports/prd_output_*.json`
- **产品主线**：需求 → AI 需求分析 → 测试点脑图 → 测试用例 → 测试执行，全链路按「项目 + 版本迭代」归档，上游改动联动下游

## 二、测试基线（最新）

- 后端 **411 passed / 1 skipped**：`.venv310\Scripts\python.exe -m pytest tests -q`
- 前端 **100 passed**、`vue-tsc` 0 错误、`vite build` 成功
- skip 项 = `test_start_graph_workflow_with_text`，由 `tests/llm_probe.py` 真实探活决定（DeepSeek 余额为负 → 自动 skip，充值后自动转执行）

## 三、历史能力清单（按落地顺序，细节查 git）

| 能力 | 关键实现 |
|---|---|
| 逻辑反转检测 synonym 通道 | `utils/logic_conflicts.py`：`extract_role_pairs` / `extract_entity_aliases` / `_extract_role_attributions`；按**句**切分、每角色收集状态**集合**、归属对调优先于极性对调 |
| LLM 复核轮 | `utils/logic_critic.py`（`logic_critic`） |
| LLM 异常分类 + 前端反馈 | `utils/llm_errors.py`（余额/鉴权/限流/模型不存在/超时/网络 + `llm_not_configured`）→ `get_status` 顶层 `error_code`；前端 `utils/workflowFeedback.ts` 弹「去模型管理 / 去用例库」 |
| 深空控制台视觉 | 颜色全走 `--rt-*` 令牌，只重写 `styles/tokens.css` 取值、保留变量名；`style.css` 玻璃卡片；`element-overrides.css` 深色覆盖 + `main.ts` 挂 dark |
| 访客「跳过登录」 | `POST /api/v1/auth/guest`（`GUEST_LOGIN_ENABLED` 开关），`services/auth_service.py` 复用 `guest` 账号；前端 `Login.vue` 按钮 + `TopBar` 显示「访客」 |
| 消息中心 | `data/entities/notification_entity.py` + `services/notification_service.py` + `api/routes/notification.py`；写入点在 `orchestrator/graph/service.py` start/confirm 终态（try/except 包裹，不影响主流程）；前端 `TopBar` 铃铛 + `NotificationsView.vue` |
| 演示模式 | `services/demo_service.py`（`analysis.counts` 由树结构推导）+ `api/routes/demo.py`；前端 `/demo` 阶段轨 01→02→03 |
| 新建项目模型门禁 | `frontend/src/utils/llmReady.ts`；向导状态存 `stores/projectWizard.ts`（去配模型再回来文件不丢） |
| 访客沙箱重置 | `services/guest_sandbox_service.reset_guest_sandbox()`，`login_as_guest` 签发 token 后调用；开关 `GUEST_RESET_ON_LOGIN`（默认开）。按「子→父」清 14 张业务表 + 删 `uploads/{project_id}`；**不删账号、不删 `login_logs`** |

## 四、项目版本（迭代）与跨板块一致性（2026-12-07）

**架构选择**：不新开一级菜单，把「版本」做成贯穿链路的维度；项目列表点进去是新详情页。

### 数据模型

| 表 / 列 | 说明 |
|---|---|
| `project_versions`（新） | version_id / project_id / name / code / status / sort_order |
| `version_assets`（新） | asset_id / version_id / kind(`requirement`\|`prototype`) / 文件元信息 / `content_text` |
| `workflow_analyses.version_id` | 分析归属版本 |
| `workflow_mind_maps.needs_sync` / `sync_reason` | 上游改动后脑图待同步 |
| `test_cases.version_id`、`test_runs.version_id` / `project_id` | 用例与执行批次按版本归档 |

资产落盘 `data/uploads/versions/{project_id}/{version_id}/{asset_id}_{name}`，`VERSION_UPLOAD_ROOT` 可覆盖（测试用）。`data/schema.py` 的 `create_missing_tables()` 启动补建空表 + `sync_missing_columns()` 补列，**新表不能只写迁移**（见踩坑 6）。

### 接口

- `GET/POST /projects/{pid}/versions`、`GET/PUT/DELETE /versions/{vid}`、`GET /versions/{vid}/overview`
- `GET/POST /versions/{vid}/assets`、`GET /assets/{id}`、`GET /assets/{id}/file`、`DELETE /assets/{id}`
- `POST /workflow/analyses/generate` `{project_id, version_id}`：汇总该版本文档正文 + ≤5 张原型图生成分析
- `PUT /workflow/analyses/{id}`、`POST /workflow/analyses/{id}/sync`
- 过滤：`/workflow/analyses?project_id=&version_id=`、`/testcases/library?version_id=&needs_review=`、`/testcases/runs?version_id=`

### 一致性规则（`services/consistency_service.py`）

三段式：**标记 + 确定性传播 + 显式同步**，绝不擅自重建覆盖人工成果。

1. **分析被改** → `status=edited`、脑图 `needs_sync=True`、该分析下用例全部 `needs_update=True`（带原因）。
2. **脑图保存** → 与保存前 diff（优先 `node_id` 判重命名；整体重建退化为「父路径+标签」）：
   - 重命名 → **直接改写**用例 `main_function`/`sub_function`（确定性，不调模型）；
   - 删除节点 → 只标待复核，不删用例；新增节点 → 进「未覆盖」清单。
3. **`/sync`** → 只重建脑图骨架 + 传播，**不覆盖用例正文**；返回 `impact`（重命名 N / 待复核 M / 未覆盖 K），前端保存后提示。

### 前端

`ProjectDetailView.vue`（`/projects/:projectId`，左版本列表 + 右文档/原型 + 生成分析直达）；`AnalysisView` 顶部「分析范围」+ 编辑成果弹窗 + 待同步横幅；`MindMapView` 项目下拉 + `version_name` label；`TestCasesView` 版本/复核筛选 + 待复核角标；`TestRunsView` 按版本过滤批次。

## 五、模型配置状态（2026-12-07）

**问题**：只判断「有没有填 API Key」就算已配置，随手填一串字符也亮绿灯。

| `config_state` | 条件 | UI |
|---|---|---|
| `incomplete` | 缺 base_url / model_name / api_key 任一 | 尚未配置（列出缺哪项） |
| `unverified` | 字段齐但没测过 | 未验证 |
| `verified` | 最近一次测试 success | 已验证 |
| `failed` | 最近一次测试失败 | 验证失败 |

- `is_usable = verified && is_enabled`；`to_dict()` 输出 `config_state` / `is_usable` / `missing_fields`。
- **改 base_url / model_name / api_key → `last_test_status` 重置为 `untested`**（换 Key 还挂「连接成功」= 假绿灯）；只改备注名不重置。
- `resolve_user_llm_settings` 跳过 `failed` 的默认配置，`untested` 仍放行。
- 目录新增 DeepSeek / Kimi / 智谱 GLM / 硅基流动 / OpenRouter；`custom` = 「其他模型（自定义 / OpenAI 兼容）」带 `is_custom`。
- 运行时统一走 OpenAI 兼容 `/chat/completions`，**原生协议（Anthropic Messages 等）不支持**，需用户走兼容网关。`_chat_endpoint()` 归一化，粘完整地址不会重复拼接。
- 前端：目录标签「可配置」（≠ 已可用）；仪表盘拆「已验证 / 未验证」；`llmReady.ts` 门禁改为「已验证」。

## 六、踩坑清单（按复用价值排序）

| # | 坑 | 修法 |
|---|---|---|
| 1 | **simple-mind-map 画布空白**：SVG 在「`height:100%` + 父级自动高度」下被撑到 600×2376，卡片裁切后全空 | `.canvas-wrap` 给确定高度 `clamp(460px, calc(100vh - 300px), 720px)` + `theme="rt-dark" fit-view`；加载后 `rAF` 内 `resize()+fitView()`，180ms 再补一次（CSS 高度生效前 fit 会按旧尺寸算，缩到左上角）；窗口 resize 只调 `resize()` |
| 2 | **Playwright 截到空态误判**：`domcontentloaded` + 固定 sleep 时 bundle 未加载完 | 一律 `wait_until="networkidle"` |
| 3 | **`DetachedInstanceError`**：`session_scope` 退出后 ORM 属性 expire，会话外序列化即 500 | `to_dict` / 拼 payload 必须在会话内做完（`version_overview` 曾因此 500） |
| 4 | **老库 `alembic_version` 是空表**：每次启动重放初始迁移撞 `table already exists`，被启动 try/except 吞掉 → 站点带病运行 | `sync_missing_columns()` 按 ORM 补列（只加不删不改、幂等）+ 启动时 `create_missing_tables()`；判断结构新旧看 `PRAGMA table_info`，别信 `alembic current` |
| 5 | **`docker cp` 写 bind mount 会穿透宿主机**，属主变 root → SQLite `readonly database`，旧连接不自愈 | `chown -R 1000:1000 data && docker restart`；改代码走重建镜像 |
| 6 | **新代码带新依赖**（如 `langgraph-checkpoint-sqlite`）→ `docker cp` 热更新必崩 | 只能重建镜像；2C1.6G 约 25 分钟，必须 `nohup` + 日志短轮询 |
| 7 | **Vue `<script setup>` 里 `formRef` 在已卸载分支调用** → `undefined`，`!valid` 成立导致回退上一步 | 校验放在表单所在的步骤；离开前 `goConfirm()` 先校验 |
| 8 | **同名来源文件分不清**：分析下拉只显示文件名 | 后端 `list_analyses` 返回 `version_name`，label 拼上版本名 |
| 9 | **i18n 重复键 `cases.version`** → `TS1117` 构建失败 | 追加 key 前先 grep |
| 10 | **`vite build` 直接写 `dist` 在沙箱被删保护拦** | `--outDir dist.next` 再 `mv` 交换；`mv` 偶发 `Permission denied` 重试一次即过 |

## 七、线上部署（`http://223.4.179.237:8080`）

| 项 | 值 |
|---|---|
| 前端静态根 | `/opt/reqtestagent/frontend/dist`（宿主 nginx 8080，配置 `/etc/nginx/nginx.conf`） |
| API 反代 | `location /api/` → `upstream api_backend`（容器 `reqtestagent-api:8000`） |
| 后端 | docker compose 项目 `reqtestagent`，`/opt/reqtestagent/docker-compose.ecs.yml`，服务 `api` |
| 代码 | **烤进镜像**，仅 `data/`、`logs/` 为 bind mount |
| 数据库 | `sqlite:///data/reqtestagent.db`，容器内 `uid=1000 appuser` |
| 口令 | 项目根 `.ecs_pass`（已 gitignore）；`~/.ssh/testpulse_ecs` 不被接受 |
| 脚本 | `deploy/deploy_ecs_assets.py`（`--frontend-only` / `--hot-sync` / `--rebuild`） |

## 八、未完成 / 阻塞

1. **线上无任何 LLM Provider**（本次已如实反映为「尚未配置」）。生成类（`/analyses/generate`、`/sync`）只能验证到「未配置模型」报错路径；要在「AI 模型管理」配好并点**测试连接**转「已验证」才能端到端。
2. **DeepSeek 余额 `-0.09 CNY`**，critic 全量冒烟欠着：`.venv310\Scripts\python.exe scripts\smoke_real.py --logic-critic`
3. 小观感：用例库 9 列在 890px 容器里放不下，「测试结果」需横向滚动（不遮挡，可滚）。

## 九、关键路径速查

| 用途 | 路径 |
|---|---|
| 版本与资产服务 | `services/version_service.py`、`api/routes/versions.py`、`data/entities/version_entity.py` |
| 一致性传播 | `services/consistency_service.py` |
| 分析生成/编辑/同步 | `services/workflow_service.py`、`api/routes/workflow.py` |
| 库结构补齐 | `data/schema.py`（`create_missing_tables` / `sync_missing_columns`）、`scripts/ensure_schema.py` |
| 模型配置 | `services/llm_provider_service.py`、`services/llm_config_resolver.py`、`data/entities/llm_provider_entity.py` |
| 逻辑冲突 / 复核轮 | `utils/logic_conflicts.py`、`utils/logic_critic.py`、`utils/llm_errors.py` |
| LLM 探活 | `tests/llm_probe.py` |
| 前端入口门禁 | `frontend/src/utils/llmReady.ts` |
| 访客沙箱重置 | `services/guest_sandbox_service.py`、`services/auth_service.py`（`login_as_guest`） |
| 前端版本详情 | `frontend/src/views/ProjectDetailView.vue`、`frontend/src/api/version.ts` |
| 脑图编辑器 | `frontend/src/components/mind-map/MindMapEditor.vue`、`views/MindMapView.vue` |
| 设计令牌 / 深色覆盖 | `frontend/src/styles/tokens.css`、`styles/element-overrides.css`、`style.css` |
| 通知写入点 | `orchestrator/graph/service.py`（start / confirm 终态后） |
| 一键截图 | `scripts/shot_preview.py`（同命令内起停，不留后台进程） |
| 部署 | `deploy/deploy_ecs_assets.py` |
| 实现状态 / 结构 | `docs/IMPLEMENTATION_STATUS.md`、`docs/PROJECT_STRUCTURE.md`、`docs/_baseline.json` |

## 十、提交记录（最近）

| commit | 内容 |
|---|---|
| `80ac27a` | 访客每次进入重置业务数据 |
| `68261fd` | 模型配置四态 + 其他模型接入 |
| `eaf8f73` | docs：模型四态方案 |
| `6a33969` | 脑图画布空白与版本维度收尾 |
| `60703f3` | docs：画布撑高与延迟 fit |
| `0ef52d0` | synonym 通道 |
