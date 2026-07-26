# ReqTestAutoAgent 阿里云部署与 GitHub 上传执行计划

## Context

用户需要将 ReqTestAutoAgent（测试用例智能生成 Agent）项目部署到阿里云 ECS 并同步上传至 GitHub，作为简历项目展示。项目已有 Docker 多服务编排、CI/CD 工作流，但缺少 `nginx.conf`、部署脚本和生产环境配置。预算 ≤ 100元/月。

---

## 一、域名设计

| 序号 | 域名 | 首年价格 | 推荐理由 |
|------|------|----------|----------|
| **1** | **reqtest.pro** | ~29元 | 简洁专业，"req"+"test" 直接对应需求测试核心业务，.pro 后缀暗示专业工具定位 |
| 2 | autotestkit.com | ~55元 | 描述性强，"auto test kit" 完整传达含义，.com 国际通用 |
| 3 | testforge.cn | ~29元 | 创意命名，"test forge" 有品牌感，.cn 国内备案方便 |

> **推荐首选**: `reqtest.pro` — 短小精悍，与项目名 ReqTestAutoAgent 高度一致。

---

## 二、阿里云产品选型

| 产品 | 规格 | 月费用 |
|------|------|--------|
| ECS 轻量应用服务器 | 2核4G, 50GB SSD, 3Mbps | ~70元 |
| 域名 reqtest.pro | .pro 后缀 | 首年29元（~2.5元/月） |
| SSL 证书 | Let's Encrypt 免费 | 0元 |
| CDN 加速 | 前10GB免费 | 0元 |
| **合计** | | **~72元/月** ✅ |

---

## 三、GitHub 上传流程

### 步骤概览

1. **注册 GitHub 账号** → 访问 https://github.com 注册
2. **创建仓库** → 名称: `ReqTestAutoAgent`，Public，不初始化 README
3. **本地初始化 Git** → 在 `e:\ReqTestAutoAgent` 执行 `git init`
4. **检查 .gitignore** → 项目已有完整配置（排除 .env, *.db, logs/, node_modules/ 等）
5. **提交代码** → 语义化 commit message
6. **推送** → `git remote add origin` + `git push -u origin main`
7. **创建 develop 分支** → 符合项目分支策略
8. **配置 GitHub Secrets** → 阿里云 SSH 密钥、数据库密码等

### 上传前检查清单

- [ ] `.env` 文件未被提交（已在 .gitignore）
- [ ] `*.db` 文件未被提交
- [ ] `node_modules/` 未被提交
- [ ] `logs/` 目录未被提交
- [ ] 无敏感信息硬编码（API Key、密码等）

---

## 四、阿里云部署步骤

### 4.1 需要新建的文件

| 文件 | 路径 | 用途 |
|------|------|------|
| `nginx.conf` | `e:\ReqTestAutoAgent\nginx.conf` | Nginx 反向代理 + 前端静态文件 serve + SSL |
| `scripts/deploy.sh` | `e:\ReqTestAutoAgent\scripts\deploy.sh` | 一键部署脚本 |
| `.github/workflows/deploy-aliyun.yml` | 项目内 | 阿里云专用 CI/CD 工作流 |

### 4.2 部署操作流程

1. **安全组配置** → 开放 22(SSH/办公IP), 80(HTTP), 443(HTTPS)
2. **SSH 连接 ECS** → 安装 Docker + Docker Compose
3. **创建项目目录** → `/opt/reqtestagent/{ssl,data,logs,backups}`
4. **克隆代码** → `git clone` 从 GitHub 拉取
5. **配置 .env** → 生产环境变量（数据库密码、LLM Key、CORS 域名等）
6. **启动 Docker** → `docker-compose up -d`（5个服务：api, db, redis, nginx, worker）
7. **SSL 证书** → acme.sh + 阿里云 DNS API 自动签发 Let's Encrypt
8. **DNS 解析** → A 记录指向 ECS 公网 IP
9. **CDN 加速** → 阿里云 CDN 加速前端静态资源（可选）

### 4.3 关键配置

**docker-compose.yml 调整**:
- 确认 nginx 容器挂载 `./nginx.conf:/etc/nginx/nginx.conf:ro`
- 确认 `./ssl:/etc/nginx/ssl:ro`
- 前端构建产物挂载到 nginx 容器

**CORS 更新** (`api/main.py`):
- 添加 `https://reqtest.pro` 到允许的 origins

**GitHub Actions Secrets**:
- `ALIYUN_HOST`, `ALIYUN_USERNAME`, `ALIYUN_SSH_KEY`
- `PROD_DB_PASSWORD`, `PROD_SECRET_KEY`, `OPENAI_API_KEY`

---

## 五、验证测试方案

| 测试项 | 验证方法 | 预期结果 |
|--------|----------|----------|
| 容器状态 | `docker-compose ps` | 5 个容器均为 Up |
| API 健康检查 | `curl https://reqtest.pro/health` | `{"status":"healthy"}` |
| SSL 证书 | 浏览器访问 | 锁图标，证书有效 |
| HTTP→HTTPS | `curl -I http://reqtest.pro` | 301 跳转 |
| 前端页面 | 浏览器访问 | Vue 应用正常显示 |
| Swagger 文档 | `https://reqtest.pro/docs` | API 文档正常 |

---

## 六、时间估算

| 阶段 | 任务 | 时间 |
|------|------|------|
| 1 | GitHub 注册 + 仓库创建 + 代码上传 | 0.5天 |
| 2 | 创建 nginx.conf + 部署脚本 | 0.5天 |
| 3 | 域名注册 + ECS 环境配置 | 0.5天 |
| 4 | Docker 部署 + 调试 | 0.5天 |
| 5 | SSL 证书 + DNS 解析 | 0.5天 |
| 6 | CI/CD 适配 | 0.5天 |
| 7 | 全链路验证 + 文档 | 0.5天 |
| **合计** | | **3.5 工作日** |

---

## 七、需要用户提供的信息

执行过程中需要以下信息，请准备：

1. **ECS 服务器信息**: 公网 IP、操作系统版本、SSH 登录方式（密码或密钥）
2. **阿里云 AccessKey**: 用于 DNS API 自动签发 SSL 证书（需 DNS 管理权限）
3. **GitHub 用户名**: 注册后告知
4. **域名选择**: 从推荐 3 个中选定一个（或自定义）
5. **LLM API Key**: 生产环境使用的 OpenAI/DeepSeek API Key