# 阶段 D：前端与思维导图对接审计（只读）

> 审计时间：2026-11-23
> 范围：frontend/src 全部 views/components/api/stores/router/i18n/utils。
> 证据均为静态源码；未启动浏览器实测（阶段 E 可选执行 UI smoke）。

---

## 1. 路由与页面矩阵

routes.ts 共 16 个正式路由页面 + 5 条 `/generate/*` 兼容路径（均指向 GenerateTest）。

| 页面 | 路由 | 菜单 | 后端 API | 加载/错误/空态 | i18n 覆盖 | 结论 |
|---|---|---|---|---|---|---|
| Login.vue | /login | — | 原生 fetch：captcha/send-sms-code/send-email-code/register/register-email；登录走 userStore | loading 22 / error 17 | 中硬编码 237 行 | 可用但未走 http.ts |
| DashboardView.vue | /dashboard | ✓ | projectApi.getList、testcaseApi.getLibraryStats、llmApi.list、getHealth | 11/2/2 | ✓（13 行中文） | DONE |
| ProjectListView.vue | /projects | ✓ | projectApi.getStats/update/delete（+列表） | 6/7/3 | ✓（9 行） | DONE |
| NewProjectView.vue | /projects/new | ✓ | projectApi.create、workflowApi.upload | 10/3/0 | ✓（15 行） | DONE |
| AnalysisView.vue | /analysis | ✓ | workflowApi.upload/listAnalyses/getAnalysis | 15/6/3 | ✓（12 行） | DONE |
| MindMapView.vue | /mindmap | ✓ | workflowApi.buildMindmap/getMindmap/listMindmapVersions/getMindmapVersion/saveMindmap | 11/10/5 | ✓（18 行） | DONE（保存模型有缺陷，见 §3） |
| MindMapReview.vue | /mindmap-review | ✗ 菜单外 | workflowGraph：start/get/confirm/cancel | 2/8/0 | **50 行中文，仅 2 处 t()** | 功能可用，i18n 差 |
| TestCasesView.vue | /testcases | ✓ | testcaseApi 库 CRUD/batch/history/stats + workflowApi.generateTestcases/listAnalyses | 13/15/3 | 51 行中文 / 134 处 t() | DONE（混合中英） |
| TestCaseDetail.vue | /testcases/:id | ✗ 菜单外 | testcaseApi.get（旧 `/testcases/{id}`） | 5/3/0 | 25 行中文 / 1 处 t() | 旧接口 + 硬编码 |
| ProviderView.vue | /models | ✓ | llmApi catalog/list/create/update/remove/test | 7/12/2 | ✓（8 行） | DONE |
| SettingsView.vue | /settings | ✓ | authApi.updateProfile/changePassword + getHealth | 7/5/0 | ✓（6 行） | DONE |
| Profile.vue | /profile | ✗ 菜单外 | authApi.changePassword + user/draft store | 2/2/0 | 50 行中文 / 5 处 t() | 部分硬编码 |
| TestVerification.vue | /verification | ✗ 菜单外 | 原生 get/post `/verification/*` | 6/8/0 | 68 行中文 / 9 处 t() | 内部验证工具 |
| WorkflowCases.vue | /workflow-cases | ✗ 菜单外 | workflowCases 列表/改/删/批删 | 5/8/0 | 44 行中文 / 3 处 t() | 可用但隐藏 |
| GuideView.vue | /guide | ✓ | 无 | — | ✓ | 静态说明页 |
| GenerateTest.vue | /generate/{functional,stress,api,ui,security} | ✗ 菜单外 | testcaseApi.create/update/batchCreate/hardDelete | 4/4/2 | 298 行中文 | **本地模拟生成**（见 §2） |

Sidebar 实际菜单仅 9 项：dashboard / projects / projects-new / analysis / mindmap / testcases / models / guide / settings（`layouts/SidebarNav.vue#L39-L52`）。

### 孤儿页面（无路由、无引用）

`views/Dashboard.vue`、`TestCases.vue`、`Requirements.vue`、`RequirementWorkflow.vue`、`Suites.vue`、`TestRuns.vue`、`MindMapPoc.vue`；`components/MindMapEditor.vue`（旧版，仅被孤儿页 RequirementWorkflow 引用）。

---

## 2. Mock / 模拟 / 静态数据

| 位置 | 事实 | 影响 |
|---|---|---|
| `GenerateTest.vue#L327/L512/L783` | `setTimeout(300/400/1800)` 人为延迟 + 本地 `generatedCases` 生成 | 页面「生成」不调用 AI，仅在本地拼装用例后调用 createLibrary 落库 |
| `GenerateTest.vue#L689` | 内置样例用例含「依赖异常mock数据」等固定内容 | 固定数据，非模型生成 |
| `GuideView.vue` | 纯静态页面 | 可接受 |
| 其余正式页面 | 未发现 mock/固定数据（全量 grep 已验证） | — |

结论：真正 Mock 的只有 `GenerateTest.vue`（历史演示页），但它仍保留 5 条路由入口，可直接访问。

---

## 3. 思维导图前端闭环

### 3.1 组件与数据流

- 正式编辑器：`components/mind-map/MindMapEditor.vue`（simple-mind-map 0.14 + Drag 插件），职责限定为实例创建/销毁/事件/尺寸自适应（注释 `#L14-L19`）。
- 适配层：`mindMapAdapter.ts` 做业务树 ↔ 渲染树转换；`types.ts` 明确「RenderNode 只出现在适配层」。
- 正式使用方：MindMapView（编辑+版本）、MindMapReview（人工审核确认）、MindMapPoc（PoC）。
- `MindMapEditor` 已处理「程序化加载触发的 data_change 不算用户编辑」（`#L44-L46`）。

### 3.2 保存 / 回显 / 版本

| 能力 | 实现 | 证据 |
|---|---|---|
| 自动保存 | 编辑后 1500ms 防抖 + 手动保存 | `MindMapView.vue#L259-L271`、`#L309-L335` |
| 保存为版本快照 | 调 `PUT /workflow/mindmap`，回填 version_no 并刷新版本列表 | `#L322-L329` |
| 版本列表/加载 | `listMindmapVersions` / `getMindmapVersion` | `#L205-L217`、api/workflow.ts |
| 保存失败保护 | catch 中保留画布与 dirty 状态 | `#L330-L332` |
| 未保存离开保护 | **未发现 beforeunload / 路由守卫拦截** | 全文件无 `beforeunload` |
| 人工审核确认 | MindMapReview 调 `/workflow/graph/{task}/confirm`，支持 confirm/edit | `MindMapReview.vue#L215-L262` |

### 3.3 关键缺陷：业务树与渲染快照未分离（P1）

`buildMapData()` 只构造 `root_node`（业务树，来自 `getBusinessTree()`），没有 simple-mind-map 的渲染快照；随后调用：

```
workflowApi.saveMindmap(analysisId, data, data, summary)   // MindMapView.vue#L322
```

即同一份业务树同时作为 `map_data` 与 `structure` 传给后端。`saveMindmap` 签名本身支持 4 个参数（analysisId, mapData, structure, changeSummary，`api/workflow.ts`），说明接口层已预留分离能力，但页面未使用。

影响：后端版本快照中的「渲染快照」并非真实画布数据（布局/主题/视图丢失），与「业务树 ≠ 渲染 JSON」的设计约束不符。

### 3.4 其他

- `MindMapPoc` 使用固定 `poc-map`，乐观锁（base_version）机制正确，但未接入正式业务。
- 节点 ID：`MindMapView` 对缺失 node_id 的节点用 `nd-${index}-${Math.random()}` 兜底（`#L109`）→ 非稳定 ID，可能造成保存后节点身份漂移。

---

## 4. i18n

- `zh-CN.ts` 508 个 key，`en-US.ts` 508 个 key，**key 集合一致，无缺失**。
- 语言切换、`vue-i18n` 初始化存在（`i18n/index.ts`）。
- 但大量页面仍硬编码中文（行数统计见 §1），尤其：GenerateTest 298、Login 237、TestVerification 68、TestCasesView 51、MindMapReview 50、Profile 50、WorkflowCases 44、TestCaseDetail 25。
- 结论：**i18n 词典完整，但页面落地不完整**，切换英文后上述页面仍显示中文，违反「不允许大量页面直接硬编码语言文本」的要求。

---

## 5. API / 状态管理一致性

| 项目 | 事实 |
|---|---|
| http.ts | baseURL `/api/v1`，请求自动带 Bearer；401 清 token + 清用例缓存 + 跳登录（`utils/http.ts#L12-L52`） |
| Login.vue | 图形验证码/短信/邮箱/注册使用原生 `fetch('/api/v1/auth/...')`，绕过 http.ts（`#L91/L327/L352/L462/L523`） |
| stores/user.ts | 登录态、用户信息、登出 |
| stores/testcaseCache.ts | 仅 GenerateTest（旧页）使用；TestCasesView 未使用 |
| stores/userDraftStore.ts | 仅 Profile 使用 |
| 用户切换清理 | 仅在 401 时清理 localStorage 缓存，主动登出是否清理需阶段 E 验证（UNVERIFIED） |
| 响应结构 | 后端并存 `BaseResponse{success,message,data}`、裸对象、分页对象三种，前端按页各自解析 |

---

## 6. 问题清单

| 级别 | 问题 | 证据 |
|---|---|---|
| P1 | 已路由的 GenerateTest 为本地模拟生成，不调用 AI | `GenerateTest.vue#L327/L783/L689` |
| P1 | 思维导图保存把业务树同时当渲染快照 | `MindMapView.vue#L311-L322`、`api/workflow.ts` |
| P1 | i18n 词典齐全但多页面硬编码中文 | §1/§4 |
| P2 | MindMapView 无未保存离开保护 | `MindMapView.vue` 无 beforeunload |
| P2 | 缺失 node_id 时用随机 ID 兜底 | `MindMapView.vue#L109` |
| P2 | Login 绕过统一 http 封装 | `Login.vue#L91-L523` |
| P2 | MindMapReview/TestVerification/WorkflowCases/Profile 不在菜单，入口隐藏 | `SidebarNav.vue#L39-L52` |
| P2 | TestCaseDetail 仍调用旧 `/testcases/{id}`（无用户隔离） | `api/testcase.ts#L21` |
| P3 | 7 个孤儿页面 + 旧 MindMapEditor 未清理 | 阶段 A §5.2 |
| P3 | testcaseCache store 仅服务旧页 | `stores/testcaseCache.ts` |

---

## 7. 阶段 D 结论

1. 正式业务页面（Dashboard/Projects/NewProject/Analysis/MindMap/TestCases/Provider/Settings）均真实调用后端，加载/错误/空态基本齐全，无明显 Mock。
2. 前端存在一条完整的「线性工作流」与一条「LangGraph 人工审核」链路，均已接通后端；后者入口仅能通过 URL 直达。
3. 思维导图库集成方式正确（simple-mind-map + 适配层 + 组件职责边界），但保存时未区分业务树与渲染快照，版本快照内容失真。
4. i18n 词典完整但落地不足；GenerateTest 是唯一的模拟数据页面且仍暴露路由。
5. 页面重复与孤儿文件较多，路由表仍保留 5 条 `/generate/*` 兼容入口指向模拟页。
