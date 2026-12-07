# CONTEXT-SUMMARY（上下文压缩摘要）

> 生成时间：2026-12-04。本文件是跨会话的「稳定事实快照」，用于上下文压缩后快速恢复。
> 只记录：目标/约束、已确认事实、已完成变更、踩坑、未完成项。不记录瞬时日志、被推翻方案、冗长成功输出。

---

## 一、项目与目标

- **项目路径**：`E:\学习课件\ReqTestAutoAgent`
- **技术栈**：FastAPI + SQLAlchemy + LangGraph；唯一可用解释器 `.venv310\Scripts\python.exe`（Python 3.10.11）
- **核心真实需求文件**：`E:\冰球反推 prd.md`
- **导出产物**：`exports/prd_output_20261203_160905.json`（131 条，修复前）、`exports/prd_output_20261203_180255.json`（192 条，修复后）
- **当前主线任务**：需求/用例一致性校验中的「逻辑反转类错误」检测——即规则法在「同义改写型反转」（把「A 队」写成「主队」等字面不重合替换）上的盲区。

## 二、测试基线（最新）

- **后端 376 passed / 1 skipped**（skip = `test_start_graph_workflow_with_text`，由 `tests/llm_probe.py` 真实探活判定；DeepSeek 余额 `-0.09` 不可用，充值后自动转为执行并通过）
- **前端 86 passed**，`vue-tsc` 0 错误，`npm run build` 成功
- 文档漂移检查通过；`docs/_baseline.json` 已重生成
- 关键测试：`tests/unit/test_logic_conflicts.py`(17)、`test_logic_critic.py`(10)、`test_llm_errors.py`(10)、`test_llm_probe.py`(6)、`tests/api/test_auth_guest.py`(4)、`tests/api/test_notifications.py`(12)、`tests/api/test_demo.py`(5)、`frontend/src/__tests__/workflow-feedback.spec.ts`(7)、`notification-store.spec.ts`(9)、`notification-text.spec.ts`(14)

## 三、已完成变更（本轮核心：第四通道 synonym）

**文件：`utils/logic_conflicts.py`（+364 行）**，新增 synonym 通道，含三个通用抽取器（不写死冰球词汇）：

1. `extract_role_pairs(text)`：抽对偶角色对（「主队在左、客队在右」「主客队」合写）。角色词限 2 字且以「队/方/名/组/端」结尾；`_strip_role_prefix` 去「分区」「固定」前缀。
2. `extract_entity_aliases(text)`：建中英同义表。两条路径——①方位对齐「X 在左」+「HOME 左」→ X↔HOME；②兜底正则 `([\u4e00-\u9fff]{2,4})、([\u4e00-\u9fff]{2,4})(?:名称)?...分别显示 \`?([A-Z]{2,6})\`?...`（非贪婪「名称」后缀）。
3. `_extract_role_attributions(text, pairs, aliases)`：按**句**抽取「受罚方→优势方」归属绑定。英文标识先归一化（HOME→主队）；每角色收集状态**集合**；状态归类：受罚方=有「受罚」且无「无罚」，优势方=有「无罚/显示/展示/优势」且无「受罚」。

**`_detect_synonym_conflicts`**：信号一（归属对调，优先）——需求绑定「主队受罚→客队优势」 vs 用例「客队受罚→主队优势」即冲突（`case_p == req_a and case_a == req_p`）；信号二（极性对调）补充。

**测试 fixture 补充**：「主队在左、客队在右」「主队受罚、客队无罚时，客队显示 Power Play」「分别显示 HOME、AWAY」。

## 四、踩过的坑与修复

1. **盲区验证**：构造 `TC-X1`（客队受罚→主队优势），原三通道全漏 → 确认盲区真实。
2. **别名抽取空**：「主队、客队名称」的「名称」被贪婪 `([\u4e00-\u9fff]{2,4})` 吞掉 → 非贪婪可选后缀修复。
3. **状态归类错误**：「无罚」被归入受罚方 → 修正为优势方（无罚即优势）。
4. **子句切分散因果**：「主队受罚、客队显示 Power Play」被逗号切成两个 chunk → 改按句（句号/分号）切分。
5. **状态覆盖**：「主队受罚」被后面「主队罚时」覆盖 → 每角色收集状态集合。
6. **死代码清理**：`_ALIAS_BIND_RE`/`_EN_TOKEN_RE`/`_PAIR_CONNECTORS` 未用常量、残留无意义循环删除。

## 五、验证结论

- 中文对调（客队受罚→主队优势）✅ 检出；英文改写对调（AWAY 受罚→HOME 优势）✅ 检出
- 正确用例（主队受罚→客队优势、HOME 受罚→AWAY 优势）✅ 不误报
- 真实产物 180255/160905 冲突数与上轮**完全一致**，synonym 零新误报

## 六、提交记录

- `0ef52d0`：`fix(validation): 逻辑反转检测补同义/角色对调通道（synonym）`

## 七、未完成项 / 下一步

- **DeepSeek 余额耗尽（HTTP 402）**：全量真实冒烟无法完成，充值后一条命令复验：
  `.venv310\Scripts\python.exe scripts\smoke_real.py --logic-critic`（已支持自动加载 `.env`）
- critic 复核轮已用真实 LLM 小样本验证 4/4（含近义改写反转），全量召回/误报率待余额恢复后测。
- 工作日志：`.workbuddy/memory/2026-12-04.md`（工作区 memory 目录）。

## 七之二、本轮新增能力（失败/低质量提示）

- `utils/llm_errors.py`：LLM 异常分类（余额不足/鉴权/限流/模型不存在/超时/网络）+ 业务错误（脑图非法/计划为空/用例全无效）
- 节点失败 → `errors[].code/title/hint/action` → `get_status` 顶层 `error_code/error_*`
- 前端 `utils/workflowFeedback.ts`：失败弹窗（余额不足→「去模型管理」/models）、质量弹窗（gate/fidelity/logic/critic→「去用例库查看」/testcases）
- 已用真实 402 端到端验证通过

## 七之三、前端视觉改造（深空控制台风格）

- 目标：与参考产品 `E:\学习课件\TestPulse Auto`（线上 `http://223.4.179.237:8081`）视觉一致；参考是 React+AntD，本项目 Vue+Element Plus，**只对齐视觉不换框架**
- 策略：全站颜色走 `--rt-*` 令牌 → **只重写 `styles/tokens.css` 取值、保留变量名**，页面自动转深色，再逐层改画布/EP 覆盖/外壳/原子组件/页面
- 已改：`tokens.css`（深空调色板）、`style.css`（三点光晕+点阵画布、玻璃卡片）、`element-overrides.css`（527 行深色覆盖）+ `main.ts` 挂 dark、`layouts/*`、`components/ui/*`、`Login.vue`（顶部品牌栏 + 01/02/03 等宽序号 + 底部等宽事实条）、`DashboardView`、`SettingsView`
- 顺带修：范围日期选择器被 `el-input__wrapper` 的 `flex-grow:1` 撑满整行；设置页「主题外观」文案与实际主题矛盾
- 坑：`@import` 远程字体让 vitest 解析 CSS 时联网失败 → 改本地字体栈；沙箱内 `vite dev` 因依赖重优化触发批量删除保护 → 用 `vite preview` 托管 `dist` 验证；Python playwright 需 `executable_path` 指向 chromium-1255
- 验证：`vue-tsc` 0 错误、前端 60 passed、build 成功、Playwright 逐页截图并与参考站点实拍比对

## 七之四、访客「跳过登录」

- 后端：`POST /api/v1/auth/guest`（`api/routes/auth.py`）→ `services/auth_service.py` 自动创建/复用 `guest` 账号（`data/repositories/user_repository.py`），受 `GUEST_LOGIN_ENABLED` 开关控制；`api/main.py` 中间件白名单放行该路径
- 前端：`Login.vue` 分隔线 + 「跳过登录，直接浏览」按钮 + 访客提示；`TopBar.vue` 顶栏显示「访客」；`SidebarNav.vue` 角色文案映射；`api/auth.ts`、`stores/user.ts` 新增 `loginAsGuest`；i18n 双语 key
- 验证：`tests/api/test_auth_guest.py` 4 条 + 前端 `user-store.spec.ts`；Playwright 真实点击 → `/dashboard`，顶栏「访客」，无 4xx/5xx（截图 `temp/e2e_shots/login_page.png`、`dashboard_guest.png`）

## 七之五、LLM 依赖用例改为真实探活

- 问题：`LLM_AVAILABLE = bool(settings.LLM_API_KEY)` 只看 key 是否存在，余额耗尽（402）时用例照跑并失败，把计费问题伪装成代码缺陷
- 修复：新增 `tests/llm_probe.py`（复用 `LLMProviderService._probe`，`max_tokens=1`，进程内缓存），`test_start_graph_workflow_with_text` 改为运行时 `pytest.skip(reason)`；新增 `tests/unit/test_llm_probe.py` 6 条
- 结果：全量回归不再需要 `--deselect`，稳定 359 passed / 1 skipped

## 七之六、消息中心（通知）

**后端**

- 实体 `data/entities/notification_entity.py`：`id / user_id / category / level / title / body / link / is_read / created_at`，`data/repositories/notification_repository.py` 封装查询与批量更新
- 服务 `services/notification_service.py`：`create`、`list`（按 user 过滤 + 分页）、`unread_count`、`mark_read`、`mark_all_read`、`delete`、`clear_read`
- 路由 `api/routes/notification.py`，前缀 `/api/v1/notifications`：`GET /`、`GET /unread-count`、`POST /{id}/read`、`POST /read-all`、`DELETE /{id}`、`DELETE /read`；`api/main.py` 注册
- 触发点 `orchestrator/graph/service.py`：`start` / `confirm` 落终态后写通知——成功（含 saved/skipped 计数）、失败（带结构化错误码与摘要）、待人工审核；写通知异常 `try/except` 包裹，绝不影响主流程

**前端**

- `api/notification.ts`、`stores/notification.ts`（轮询未读数，间隔可配，页面隐藏时暂停）、`utils/notificationText.ts`（标题/正文/语气/相对时间，未知 category 有兜底文案）
- `layouts/TopBar.vue`：铃铛徽标 + `el-popover` 下拉（`popper-class="rt-notify-popover"`，`@show` 时刷新），点击条目**先关浮层再跳转**
- `views/NotificationsView.vue`：全部 / 未读 tab、全部已读、清空已读、点击跳转；`router/routes.ts` 新增 `/notifications`
- `views/MindMapReview.vue`：支持 `?task=<id>` 深链恢复，通知里的 link 可直接落到具体任务

**测试**：`tests/api/test_notifications.py`（12）、`notification-store.spec.ts`（9）、`notification-text.spec.ts`（14）

**失败文案**：未配置模型时原报 `unknown`「发生未识别的错误」，已新增 `llm_not_configured` 分类（`utils/llm_errors.py`，action=`update_config` → 前端跳 `/models`）。该判断必须排在鉴权之前，否则原文里的 `api_key` 字样会被误判成「Key 无效」。

## 七之七、演示模式（Demo）

**目标**：把首页原本的占位卡片变成可点的完整演示链路，未登录/未配 LLM 也能看到产品形态。

- 后端 `services/demo_service.py`：预置购物车需求、测试点脑图、规则条款、风险、用例；`analysis.counts` **由树结构推导**（不写死），保证与真实流程口径一致
- 路由 `api/routes/demo.py`：`GET /api/v1/demo/dataset`（需登录），`api/main.py` 注册；测试 `tests/api/test_demo.py`（5）
- 前端 `api/demo.ts`、`views/DemoView.vue`：阶段轨 01 需求解析 → 02 测试点脑图 → 03 测试用例；`router/routes.ts` 新增 `/demo`
- 入口：`SidebarNav.vue` 与 `DashboardView.vue` 的演示卡片均改为 `router.push('/demo')`；删除旧的 `composables/demoMode.ts`
- i18n：新增 `demo.*`、`dashboard.demoHint`、`models.demoNote`，删除 `dashboard.demoDesc` / `dashboard.demoPending`
- `MindMapEditor.vue`：注册 `MindMap.defineTheme(DARK_THEME, …)` 深色主题（原白底与深空风格冲突），首次渲染后 `view.fit()` 解决字太小与右侧裁切；类型断言用 `as unknown as` 收窄
- 布局坑：脑图阶段要占整行，`.demo-grid--wide` 被基础两栏规则覆盖 → 提升特异性为 `.demo-grid.demo-grid--wide`

## 七之八、新建项目的模型门禁

**两个 bug 一起修**

1. **「创建项目」退回上一步**：确认页 `v-else` 分支里配置表单已卸载，`formRef.value?.validate()` 拿到 `undefined` → `!valid` 成立 → `step = 1`。改为配置页「下一步」调 `goConfirm()` 先校验，确认页只判 `form.name` 与文件数。
2. **未配置模型时无提示**：改为进入页面即探测，未就绪时顶部横幅提示，点「创建项目」再拦一次并弹「去模型管理」。

**判定口径**（`frontend/src/utils/llmReady.ts`）：用户配置里存在「**已验证 + 启用**」的项 → 就绪；否则看 `/health` 的 `llm === 'healthy'`（`.env` 全局密钥这条回退路径）；两个探测都失败时**不阻断**，交给真实调用报错。

> 2026-12-07 修正：口径原本是「启用 + 有密钥」，于是随手填一串字符就被当成已配置，用户走到生成才收到 401。详见「七之十一」。

**状态保留**（`frontend/src/stores/projectWizard.ts`）：向导的 step / files / form 放到模块级，去配置模型再回来文件不丢；`preserveOnNextMount` 控制「下次进入是否恢复」，`skipLeaveGuard` 让这次离开不弹「放弃创建」。

## 七之九、库结构漂移导致 500（no such column）

**现象**：`/analysis` 页左侧「分析记录」报 `Request failed with status code 500`；后端日志 `sqlalchemy.exc.OperationalError: no such column: workflow_analyses.project_id`。

**根因链**（三层，缺一不可）

1. 线上库是早期 `create_all()` 建的，后来 ORM 陆续加列（`project_id`、`requirement_id`、`test_cases.case_no` 等 22 列），但**没有对应迁移**；
2. `create_all()` 只建缺失的表，**不会给已有表加列**，所以每次「建表成功」都是假象；
3. 线上 `alembic_version` 是**空表**，每次启动都从初始迁移 `9364fac4f4c8` 重放 → 撞 `table suite_case_relations already exists` → `api/main.py` 的启动 `try/except` 把异常吞成一行 `应用启动失败`，站点照常起来但结构永远不更新。

**修复**

- `data/schema.py` 新增 `sync_missing_columns(url)`：按 ORM 元数据逐表比对，`ALTER TABLE ADD COLUMN` 补齐缺失列，只加不删不改、幂等；`upgrade_database()` 里**迁移失败也继续执行对齐**（记 ERROR 后降级），避免再出现「静默带病启动」。
- 非空且无默认值的列不硬加，打 warning 提示补迁移。
- `scripts/ensure_schema.py` 提供手动入口：`python scripts/ensure_schema.py [db_url]`。
- 线上处置：补列后 `alembic stamp head`（业务表当时全为空，只有 1 个 guest 用户，无数据风险），之后启动日志干净、`alembic current = p9_user_task_models (head)`。

**验证**：`/workflow/analyses`、`/projects`、`/testcases/library`、`/testcases/stats`、`/notifications/unread-count`、`/llm/providers`、`/demo/dataset` 全部 200；`/analysis`、`/testcases`、`/projects` 页面无「加载失败」。

## 七之十、项目版本（迭代）与跨板块一致性（2026-12-07）

**需求**：项目里要按版本迭代存放需求文档与 UI 原型；AI 需求分析/脑图/用例/执行都要能「选项目 + 选版本」生成；分析成果可人工改；改上游要正确带动所有下游。

**架构选择**：不新开一级菜单，而是把「版本」做成贯穿现有链路的维度，并在项目列表下新增详情页承载版本与资产。

### 数据模型

| 表 / 列 | 说明 |
|---|---|
| `project_versions`（新） | version_id / project_id / name / code / status / sort_order |
| `version_assets`（新） | asset_id / version_id / kind(`requirement`\|`prototype`) / 文件元信息 / `content_text`（文档正文） |
| `workflow_analyses.version_id`（新列） | 分析归属版本 |
| `workflow_mind_maps.needs_sync` / `sync_reason`（新列） | 上游改动后脑图待同步 |
| `test_cases.version_id` / `test_runs.version_id` / `test_runs.project_id`（新列） | 用例与执行批次按版本归档 |

`data/schema.py` 新增 `create_missing_tables(url)`，启动时先补建缺失表再补列 —— 迁移链在老库不可靠（见七之九），新表不能只靠迁移。

### 接口

- `GET/POST /projects/{pid}/versions`、`GET/PUT/DELETE /versions/{vid}`、`GET /versions/{vid}/overview`
- `GET/POST /versions/{vid}/assets`、`GET /assets/{id}`、`GET /assets/{id}/file`、`DELETE /assets/{id}`
- `POST /workflow/analyses/generate` `{project_id, version_id}`：汇总该版本文档正文 + 原型图（≤5 张）生成分析
- `PUT /workflow/analyses/{id}`：人工编辑摘要/测试点/结构化事实
- `POST /workflow/analyses/{id}/sync`：按当前分析重建脑图并传播
- `GET /workflow/analyses?project_id=&version_id=`、`GET /testcases/library?version_id=&needs_review=`、`GET /testcases/runs?version_id=`

### 一致性规则（`services/consistency_service.py`）

1. **分析被改** → `analysis.status=edited`、脑图 `needs_sync=True`、该分析下所有用例 `needs_update=True`（带原因）。
2. **脑图保存** → 与保存前结构做 diff（优先按 `node_id` 判重命名，整体重建退化为「父路径+标签」判增删）：
   - 主/子功能重命名：**直接改写**用例的 `main_function` / `sub_function`（确定性，不调模型）；
   - 节点删除：对应用例标记待复核，**不自动删**；
   - 新增节点：进入「未覆盖」清单。
3. **同步下游**：只重建脑图骨架 + 结构传播，**不覆盖人工改过的用例正文**；返回影响报告。
4. 保存脑图接口把 `impact` 一起返回，前端保存后提示「重命名 N 处 / 待复核 M 条 / 未覆盖 K 个」。

### 前端

- 新增 `views/ProjectDetailView.vue`（路由 `/projects/:projectId`）：左版本列表、右版本资料（文档列表 + 原型缩略图 + 预览/下载/删除）、「生成 AI 需求分析」直达 `/analysis?analysis_id=...`。
- `AnalysisView`：顶部「分析范围」= 项目 + 版本；「按版本生成分析」；「编辑分析成果」弹窗（摘要 + 测试点增删改）；待同步横幅 + 「同步下游」。
- `MindMapView`：工具栏加「分析范围」项目下拉（分析下拉 label 拼上 `version_name`，避免同名来源文件分不清）；保存后额外提示传播结果。
- `TestCasesView`：版本筛选、复核状态筛选、标题列「待复核」标记；顺手修了 `loadProjects` 读错字段（`project_list` → `items`）导致项目下拉永远为空、以及固定右列遮住「测试结果」列的布局问题。
- `TestRunsView`：从项目详情进入时按版本过滤批次。

### 脑图画布空白（踩坑，已修）

`/mindmap` 页面一度整片空白，诊断脚本量到 `.mind-map-editor__canvas` 是 **600 × 2376**：simple-mind-map 的 SVG 在「`height:100%` + 父级自动高度」的组合下会一路撑开，卡片 `overflow` 裁掉后只剩空白。

修法两条：

1. `.canvas-wrap` 给**确定高度** `clamp(460px, calc(100vh - 300px), 720px)`，并给编辑器加 `theme="rt-dark" fit-view`；
2. 数据加载后延迟 `refitCanvas()`（`rAF` 内 `resize()+fitView()`，再 `setTimeout(180ms)` 补一次 `fitView()`）—— CSS 高度生效前 `fit` 会按旧尺寸算缩放，脑图会缩到左上角；窗口 `resize` 只调 `resize()` 重算尺寸，不动用户当前缩放。

修复后线上实测 `canvas 600×584`、`g.smm-node` 7 个、内容水平垂直居中。

### 验证

- 后端 **397 passed / 1 skipped**（新增版本 7 条含 `test_overview_with_existing_analysis_does_not_detach`、一致性 7 条、建表 1 条）；前端 **97 passed**，`vue-tsc` 0 错误。
- 线上实测：建版本 → 传 md（解析出正文）+ png → 概览计数正确 → 下载 200；分析详情 `testcase_count=3`、`needs_sync=true`；脑图把子功能「连续失败锁定」改名为「连续失败锁定与解锁」后，`impact.renamed[0].cases=1` 且用例 TC-0003 的 `sub_function` 同步变更（随后已还原）。
- 截图：项目详情、分析范围筛选、编辑弹窗、待同步横幅、用例待复核标记、脑图画布，控制台无 4xx/5xx。

**注意**：`/versions/{id}/overview` 曾在有分析记录时 500（`DetachedInstanceError`）—— `session_scope` 退出后 ORM 实例被 expire，序列化必须在会话内完成，已加回归测试兜住。

**未验证**：`POST /analyses/generate` 与 `/sync` 需要真实模型；线上仍未配置 Provider，只能验证到「未配置模型」的报错路径。

## 七之十一、模型配置状态与自定义模型接入（2026-12-07）

**问题**：只要填了 API Key 就算「已配置」，随手填一串字符也亮绿灯；模型目录只有固定几个厂商，接不了没预设的服务。

### 状态机（`data/entities/llm_provider_entity.py`）

| `config_state` | 条件 | UI 文案 |
|---|---|---|
| `incomplete` | 缺 `base_url` / `model_name` / `api_key` 任一 | 尚未配置（并列出还缺哪几项） |
| `unverified` | 字段齐全，但从未测试或改动过参数 | 未验证 |
| `verified` | 最近一次测试 `success` | 已验证 |
| `failed` | 最近一次测试失败 | 验证失败 |

- `is_usable = verified && is_enabled`，只有它为真才算「能用」。
- `to_dict()` 额外输出 `config_state` / `is_usable` / `missing_fields`。
- **改 `base_url` / `model_name` / `api_key` 会把 `last_test_status` 重置为 `untested`**：换了 Key 还挂着「连接成功」就是假绿灯；只改备注名不影响结论。

### 运行时（`services/llm_config_resolver.py`）

`last_test_status == 'failed'` 的默认配置不再参与解析（否则每次生成都带同一个坏 Key 撞同一个错），`untested` 仍放行，不强制先点测试。

### 目录与探测（`services/llm_provider_service.py`）

- 新增预设：DeepSeek、Kimi（月之暗面）、智谱 GLM、硅基流动、OpenRouter。
- `custom` 改名「其他模型（自定义 / OpenAI 兼容）」并带 `is_custom: true`，前端选中时展示填写指引。
- 运行时统一走 OpenAI 兼容 `/chat/completions`，所以**只收录兼容接口**；原生协议（如 Anthropic Messages）需用户走其兼容网关，已在提示文案里写明。
- `_chat_endpoint()` 归一化：Base URL 填到版本段或直接粘完整 `/chat/completions` 都能用。

### 前端

- `ProviderView`：目录标签「可用」→「**可配置**」（并标注「可配置 ≠ 已可用」）；我的配置显示「已验证 X · 未验证 Y」；保存后提示「请点测试连接」。
- `DashboardView`：原来那一格「已配置」拆成「已验证 / 未验证」，无验证通过配置时 LLM 服务显示「尚未配置」并给出原因。
- `utils/llmReady.ts`：入口门禁从「有 Key」改为「已验证」，未验证不再放行（否则用户会走进必然失败的流程）。

### 验证

- 后端 **407 passed / 1 skipped**（+10：目录含其他模型、四态推导、换 Key 重置、改名不重置、resolver 跳过 failed 等）；前端 **100 passed**（+3）、`vue-tsc` 0 错误。
- 线上实测：假 Key 保存 → `unverified` / `is_usable:false`；测试 → `failed`；再换 Key → 回到 `unverified`；仪表盘「尚未配置 · 0 已验证 / 1 未验证」；新建项目页同步显示「尚未配置 AI 模型」。

## 八、线上部署（2026-12-04 已完成）

**结论**：`http://223.4.179.237:8080` 已更新为最新构建（`index-BVxLCyK4.js`），访客登录端到端可用。

**部署拓扑（实测）**

| 项 | 值 |
|---|---|
| 前端静态根 | `/opt/reqtestagent/frontend/dist`（宿主 nginx 监听 8080，配置在 `/etc/nginx/nginx.conf` 的 server 块） |
| API 反代 | `location /api/` → `upstream api_backend`（容器 `reqtestagent-api` 的 8000） |
| 后端运行 | docker compose 项目 `reqtestagent`，配置 `/opt/reqtestagent/docker-compose.ecs.yml`，服务 `api` |
| 代码位置 | **烤进镜像**，仅 `data/`、`logs/` 为 bind mount → 改代码必须重建镜像 |
| 数据库 | `sqlite:///data/reqtestagent.db`（bind mount），容器内用户 `uid=1000 appuser` |

**踩坑（重要）**

1. `docker cp` 往 bind mount 路径写会**穿透到宿主机**：回滚时 `docker cp /tmp/oldsrc/data/. container:/app/data/` 把宿主 `/opt/reqtestagent/data` 覆盖成旧版，并让文件属主变成 root
2. 属主变 root → SQLite 报 `attempt to write a readonly database`，且**已建立的连接不会自动恢复**，必须 `chown -R 1000:1000 data && docker restart`
3. 旧镜像缺 `langgraph-checkpoint-sqlite`，新代码启动即 `ModuleNotFoundError`；只能靠重建镜像补依赖（`docker cp` 热更新不可行）
4. 数据库 `alembic current` 显示 `p9_user_task_models (head)`，但实际缺 `llm_provider_configs` 表 → 仪表盘 `/api/v1/llm/providers` 500。用 `get_database().create_all()` 幂等补建（只建缺失表）
5. 镜像构建在 2 核 1.6G 机器上约 **25 分钟**（apt 装 build-essential + pip），必须远端 `nohup` 后台跑，客户端只做短轮询

**备份**：`/opt/reqtestagent/backup/{dist,src}_20261204_153629.tgz`、`reqtestagent_20261204_153629.db`
**口令**：本地 `.ecs_pass`（已加入 `.gitignore`），部署脚本 `deploy/deploy_ecs_assets.py`

## 八之二、未完成 / 阻塞

- critic 全量冒烟仍待充值（DeepSeek 余额 `-0.09`）：`.venv310\Scripts\python.exe scripts\smoke_real.py --logic-critic`
- 线上尚未配置任何 LLM Provider（仪表盘显示「未配置」），生成类功能需在「AI 模型管理」里配 key 后可用

## 九、关键路径速查

| 用途 | 路径 |
|---|---|
| 逻辑冲突检测 | `utils/logic_conflicts.py` |
| LLM 复核轮 | `utils/logic_critic.py` |
| LLM 错误分类 | `utils/llm_errors.py` |
| LLM 依赖用例探活 | `tests/llm_probe.py` |
| 访客登录 | `api/routes/auth.py`、`services/auth_service.py`、`frontend/src/views/Login.vue` |
| 消息中心后端 | `api/routes/notification.py`、`services/notification_service.py`、`data/repositories/notification_repository.py` |
| 消息中心前端 | `frontend/src/layouts/TopBar.vue`、`views/NotificationsView.vue`、`stores/notification.ts`、`utils/notificationText.ts` |
| 通知写入点 | `orchestrator/graph/service.py`（start / confirm 终态后） |
| 演示模式后端 | `api/routes/demo.py`、`services/demo_service.py` |
| 演示模式前端 | `frontend/src/views/DemoView.vue`、`api/demo.ts`、`router/routes.ts`（`/demo`） |
| 一键截图（不残留进程） | `scripts/shot_preview.py`（`python scripts/shot_preview.py login dashboard`） |
| ECS 部署 | `deploy/deploy_ecs_assets.py` |
| 前端反馈弹窗 | `frontend/src/utils/workflowFeedback.ts` |
| 前端设计令牌（深空） | `frontend/src/styles/tokens.css` |
| 前端全局画布样式 | `frontend/src/style.css` |
| Element Plus 深色覆盖 | `frontend/src/styles/element-overrides.css` |
| 其单元测试 | `tests/unit/test_logic_conflicts.py`、`test_logic_critic.py`、`test_llm_errors.py` |
| 实现状态表 | `docs/IMPLEMENTATION_STATUS.md` |
| 项目结构 | `docs/PROJECT_STRUCTURE.md` / `README.md` |
| 基线 | `docs/_baseline.json` |
| 真实需求 | `E:\冰球反推 prd.md` |
| 导出产物 | `exports/prd_output_*.json` |
