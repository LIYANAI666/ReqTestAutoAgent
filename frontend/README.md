# 前端应用 (Frontend)

基于 Vue 3 + TypeScript 构建的现代化 Web 应用。

## 技术栈

- **框架**: Vue 3 (Composition API)
- **语言**: TypeScript
- **UI库**: Element Plus
- **状态管理**: Pinia
- **路由**: Vue Router
- **HTTP**: Axios
- **构建**: Vite

## 目录说明

| 目录 | 说明 |
|------|------|
| src/views/ | 页面组件 |
| src/api/ | API调用封装 |
| src/stores/ | Pinia状态管理 |
| src/router/ | 路由配置 |
| src/utils/ | 工具函数 |
| src/types/ | TypeScript类型定义 |

## 快速启动

```bash
# 安装依赖
npm install

# 启动开发服务器
npm run dev

# 构建生产版本
npm run build

# 预览生产版本
npm run preview
```

## 页面说明

| 页面 | 路由 | 说明 |
|------|------|------|
| 登录 | /login | 用户登录 |
| 仪表板 | / | 数据概览 |
| 需求管理 | /requirements | 需求列表 |
| 测试用例 | /testcases | 用例管理 |
| 生成测试 | /generate | 智能生成 |
