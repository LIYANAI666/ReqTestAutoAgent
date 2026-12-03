# Simple Mind Map（wanglin2/mind-map）研究与 ReqTestAutoAgent 集成方案

## 1. 它是什么

仓库：https://github.com/wanglin2/mind-map  
名称：SimpleMindMap / 思绪思维导图  
许可证：仓库标注 MIT（集成前仍需检查当前版本 LICENSE）。  
定位：框架无关的 JavaScript 思维导图库，以及一个基于 Vue 2.x + Element UI 的示例 Web 应用。

需要区分：
- GitHub 仓库中的开源 JS 库和 Web 示例应用。
- 作者另行发布的桌面客户端及部分插件代码。README 明确说明客户端/插件并非该仓库开源代码。
- README 说明该开源仓库目前处于低维护状态，因此需要固定版本、评估依赖和兼容性，不应把它视为持续快速迭代的核心平台。

官方：
- GitHub：https://github.com/wanglin2/mind-map
- 文档：https://wanglin2.github.io/mind-map-docs/
- 中文 README：https://github.com/wanglin2/mind-map/blob/main/README.md
- 持久化教程：https://wanglin2.github.io/mind-map-docs/course/course18.html
- 构造函数/API：https://wanglin2.github.io/mind-map-docs/api/constructor/constructor-methods.html

## 2. 仓库整体结构与职责

当前仓库顶层主要包括：

```text
mind-map/
├── assets/                 # README、演示等静态资源
├── dist/                   # 构建产物
├── simple-mind-map/        # 核心 JS 思维导图库
├── web/                    # 基于 Vue 2.x + Element UI 的示例 Web 应用
├── README.md
├── README_EN.md
├── README_MORE_ZH.md
├── README_MORE_EN.md
├── LICENSE
├── Dockerfile
├── nginx.conf
└── package/config files
```

### 2.1 `simple-mind-map/`：核心库

这是应该被 ReqTestAutoAgent 复用的部分。

它不依赖 Vue/React 等特定 UI 框架，负责：
- 将树形节点数据渲染成 SVG 思维导图。
- 管理节点实例和节点关系。
- 提供多种布局。
- 提供节点编辑、拖拽、画布平移缩放。
- 提供主题和样式。
- 通过事件通知数据变化。
- 通过命令/API 操作节点。
- 通过插件扩展导入导出、搜索、小地图、富文本、协同等能力（具体插件需按需注册）。

可按职责理解核心内部模块（具体路径/文件名应以锁定版本源码为准）：
- Core / MindMap：实例入口、配置、生命周期。
- Render / Node：节点树和 SVG 渲染。
- Layouts：不同树形布局算法。
- View：画布平移、缩放和视图变换。
- Command / History：命令式操作、撤销和重做。
- Theme：主题、节点样式。
- Plugins：按需加载的扩展功能。
- Utils：通用工具。

不要把它误认为“AI 测试点分析器”。它只负责把给定的树形数据编辑和展示；测试点提取、业务层级判定、测试用例规划都由 ReqTestAutoAgent 自己的后端/Agent 实现。

### 2.2 `web/`：示例 Web 应用

官方仓库中的 Web 示例应用基于 Vue 2.x 和 Element UI，演示如何使用核心库构建完整思维导图产品。它可用于研究：
- 如何创建 MindMap 实例。
- 如何绑定工具栏和节点操作。
- 如何处理主题、布局和导入导出。
- 如何把本地保存方式替换为后端持久化。

**不要将这个 Vue 2 应用整体复制进你的 Vue 3 项目。** 只复用核心 npm 包，在现有 Vue 3 中自行封装组件。这样不会引入第二套 Vue 运行时、路由和状态管理。

## 3. 主要能力与适配价值

| 能力 | 对 ReqTestAutoAgent 的用途 |
|---|---|
| 树形节点渲染 | 展示根节点、主功能、子功能、测试点 |
| 节点新增/删除/编辑 | 用户修改 AI 生成的测试点 |
| 拖拽/层级调整 | 调整功能和测试点归属 |
| 布局和主题 | 提升导图可读性 |
| 撤销/重做 | 用户误操作恢复 |
| 数据变更事件 | 自动保存、标记 dirty |
| `getData` / `setData` | 获取、回显树结构 |
| `getData(true)` | 获取节点树及布局、主题、视图等完整数据（以当前版本 API 为准） |
| `setFullData` | 恢复完整导图快照 |
| Export 插件 | 导出 PNG、SVG、PDF、JSON 等（需按文档注册插件） |
| Search / MiniMap 插件 | 大型思维导图检索和导航 |

不要假设所有 README 中客户端功能都包含在开源库中。客户端专属功能要逐项核实。

## 4. 数据格式与重要 API

基本节点数据大致是树结构：

```js
{
  data: {
    text: "根节点",
    // 可包含库要求的 uid、样式等字段
  },
  children: [
    {
      data: { text: "主功能" },
      children: [
        {
          data: { text: "子功能" },
          children: [
            {
              data: { text: "测试点" },
              children: []
            }
          ]
        }
      ]
    }
  ]
}
```

注意：这只是渲染库格式示意，不是建议直接作为后端领域模型。业务模型应额外拥有稳定 ID、节点类型、来源引用、确认状态、版本 ID 等字段。

常用 API（请按固定版本的官方类型定义核实）：
- `new MindMap({ el, data, ...options })`：创建实例。
- `mindMap.getData()`：获取节点树数据。
- `mindMap.getData(true)`：获取带布局/主题/视图等配置的完整数据。
- `mindMap.setData(tree)`：设置节点树。
- `mindMap.setFullData(fullData)`：设置完整数据。
- `mindMap.on('data_change', callback)`：监听节点树变更。
- `mindMap.on('view_data_change', callback)`：监听画布视图变化。
- `mindMap.on('data_change_detail', callback)`：监听 create/update/delete 等细节（版本支持情况需核实）。
- `mindMap.destroy()`：组件卸载时销毁实例。
- `mindMap.resize()`：容器尺寸变化后按需调用。

官方持久化说明强调：可通过 `getData(true)` 获取完整数据；监听 `data_change` 和 `view_data_change` 处理数据/视图保存；加载时传入构造函数或使用 `setFullData`。不要把视图拖动造成的变化误认为业务树节点变化。

节点树渲染是异步的。实例创建、`setData`、`setFullData` 后，需要遵循官方文档的渲染完成事件，不要在树渲染完成前立即操作节点。

## 5. 推荐集成方式

### 5.1 前端封装

建议新增：

```text
frontend/src/
├── components/
│   └── mind-map/
│       ├── MindMapEditor.vue       # Vue 3 包装组件
│       ├── MindMapToolbar.vue      # 保存、撤销、重做、缩放、导出
│       ├── MindMapNodePanel.vue    # 节点属性/类型/来源详情
│       ├── mindMapAdapter.ts       # 业务 JSON <-> simple-mind-map JSON
│       └── types.ts
├── views/
│   └── mindmap/
│       └── MindMapReviewView.vue
└── stores/
    └── mindMap.ts
```

`MindMapEditor.vue` 职责：
1. 接收 `renderData`、只读状态和版本号。
2. 在 `onMounted` 中创建 MindMap 实例。
3. 监听 `data_change`，将编辑后的树转换为业务模型并通知父组件/store。
4. 防抖自动保存（建议 1-3 秒，保存失败需提示和重试）。
5. 暴露 `getSnapshot()`、`setSnapshot()`、`undo()`、`redo()` 等经过验证的包装方法。
6. 在 `onBeforeUnmount` 中注销事件并 destroy。
7. 容器尺寸变化时调用 resize。
8. 处理 AI 重新生成和用户本地编辑冲突：不能静默覆盖 dirty 数据。

### 5.2 后端保存

建议接口：
- `GET /api/v1/mindmaps/{id}`：读取业务快照。
- `GET /api/v1/mindmaps/{id}/versions`：读取版本列表。
- `POST /api/v1/mindmaps/{id}/versions`：保存一个不可变版本。
- `POST /api/v1/mindmaps/{id}/confirm`：确认当前版本并继续 LangGraph。
- `POST /api/v1/mindmaps/{id}/restore/{version_id}`：恢复历史版本（创建新版本，不删除历史）。

保存请求应包含：
- `base_version`：用户编辑基于哪个版本，防止并发覆盖。
- `business_tree`：规范化树。
- `render_snapshot`：simple-mind-map 完整渲染数据，可选。
- `change_summary`：变更摘要，可由前端/后端计算。

**当前实际实现（2026-11-14）**：
- 业务主链路不直接暴露 `/mindmaps/{id}/versions`，而是通过 LangGraph 工作流承载：`POST /api/v1/workflow/graph/start` → 中断返回测试点树 → `POST /api/v1/workflow/graph/{task_id}/confirm`（可带编辑后的 `map_data`）→ 版本写入 `mindmap_versions`。
- PoC 独立接口：`GET/POST /api/v1/mindmaps/poc/snapshot`，用 `base_version` 做乐观锁，冲突返回 409。
- 节点稳定 ID 由后端 `normalize_mindmap` 保证，adapter 优先级为 `node_id > 库 uid > 路径派生`。

### 5.3 业务类型映射

约定节点类型：
- `root`
- `main_function`
- `sub_function`
- `test_point`
- `test_scenario`（可选）

库的 `data` 可携带自定义业务字段，但应通过 adapter 明确映射，不能让 UI 库格式成为业务数据库的唯一规范。

节点唯一标识使用后端生成的 `id`。如果库自身使用 `uid`，adapter 必须保证两者稳定映射；不要每次加载/保存时重新生成节点 ID。

## 6. 关键实现风险

1. **低维护状态**：仓库 README 明确说明开源库目前处于低维护状态。锁定版本并做 PoC；建立二次封装，避免业务代码直接依赖库内部对象。
2. **Vue 版本差异**：库本身框架无关，但示例 Web 是 Vue 2。只集成核心库，不搬运 Vue 2 app。
3. **包依赖和体积**：按需注册插件；检查 SVG、Quill、Yjs 等依赖和构建兼容。
4. **数据格式耦合**：业务树和渲染树分离。
5. **自动保存风暴**：对 `data_change` 防抖；不要把 `view_data_change` 每次都创建一个业务版本。
6. **撤销/重做与服务端版本**：编辑器本地 undo/redo 不等同于数据库历史版本；两者职责分开。
7. **并发编辑**：第一阶段不做多人实时协同；通过版本号乐观锁避免覆盖。
8. **大图性能**：测试数百/数千节点的渲染、编辑和保存体验。
9. **节点拖动语义**：区分画布位置拖动与树结构移动。
10. **安全**：处理富文本、链接、图片上传，避免 XSS 和任意资源加载。

## 7. 集成 PoC 验收

在主项目大规模重构前，先做一个独立验证分支：
- Vue 3 + Vite + TypeScript 成功安装并加载核心库。
- 能渲染一个 4 层测试点树。
- 能新增、编辑、删除节点。
- 能将子节点移动到另一个父节点。
- 能监听数据变更并保存 JSON。
- 刷新页面后能从后端快照恢复。
- 能区分业务树变化和画布视图变化。
- 组件卸载/重新挂载不产生重复事件。
- 支持撤销/重做。
- 运行生产构建成功。
- 验证当前浏览器和项目 Node 版本兼容。

通过 PoC 后再纳入主业务流程。

### 7.1 PoC 验收结果（2026-11-14，锁定版本 0.14.0-fix.3，MIT）

| # | 验收项 | 结果 | 证据 |
|---|---|---|---|
| 1 | Vue 3 + Vite + TS 加载核心库 | ✅ 通过 | `vue-tsc` 0 错误、`vite build` 成功 |
| 2 | 渲染 4 层测试点树 | ✅ 通过 | 浏览器实测 11 节点，层级正确 |
| 3 | 新增 / 编辑 / 删除节点 | ✅ 通过 | 浏览器实测：11→12→11，文本修改同步画布 |
| 4 | 子节点跨父移动 | ⚠️ 未自动化 | Drag 插件已注册；SVG 节点无法被自动化工具定位，需人工拖拽复核 |
| 5 | 监听数据变更并保存 JSON | ✅ 通过 | 自动保存 + 手动保存版本，实测 v1–v6 |
| 6 | 刷新后从后端快照恢复 | ✅ 通过 | 刷新后版本 v6、11 节点、编辑文本均恢复 |
| 7 | 区分业务树与画布视图变化 | ⚠️ 部分验证 | 代码分别监听 `data_change` / `view_data_change`；视图变化缺点击级验证 |
| 8 | 卸载 / 重挂不产生重复事件 | ✅ 通过 | 切页返回后版本仍为 v6，无重复保存 |
| 9 | 撤销 / 重做 | ✅ 通过 | 撤销 12→11，重做 11→12 |
| 10 | 生产构建成功 | ✅ 通过 | `MindMapPoc` 分块 368.45 kB（gzip 106.56 kB） |
| 11 | 浏览器与 Node 兼容 | ✅ 通过 | Node v22.15.0 / npm 10.9.2，Chromium 实测 |

**PoC 期间修复的真实缺陷**：节点查找误用 `renderer.renderTree`（应为 `renderer.root`）；`SET_NODE_ACTIVE` 未登记 `activeNodeList` 导致增删失效；`setData` 回灌清空撤销历史；新建节点缺 `node_id` 导致面板选中失败；首屏异步渲染残留占位根节点。

**结论**：PoC 通过，已接入 `MindMapEditor.vue` 并用于 `/mindmap-poc` 与 `/mindmap-review`。第 4、7 项需人工补验。
