# GitHub Actions CI/CD 部署说明

## 工作流概览

本项目使用两个主要的工作流文件来实现自动化测试和部署：

### 1. CI Test (`ci-test.yml`)
自动化测试工作流，在每次push和pull request时触发。

**触发条件：**
- push 到 main 或 develop 分支
- pull request 到 main 或 develop 分支

**测试阶段：**
1. **test** - 单元测试和集成测试
   - flake8 代码检查
   - black 代码格式检查
   - 单元测试 (tests/unit/)
   - 集成测试 (tests/integration/)
   - 生成覆盖率报告并上传到 Codecov

2. **api-tests** - API接口测试
   - 依赖 test job
   - API 测试 (tests/api/)
   - 启动 API 服务器并测试端点

3. **agent-tests** - Agent测试
   - 依赖 test job
   - Agent 测试 (tests/agents/)

### 2. CI/CD Deploy (`ci-cd.yml`)
自动化部署工作流，在push到main分支或打tag时触发。

**触发条件：**
- push 到 main 分支
- 创建版本标签 (v*)
- 手动触发 (workflow_dispatch)

**部署阶段：**
1. **build** - 构建Docker镜像
   - 设置 Docker Buildx
   - 登录 Container Registry
   - 构建并推送镜像到 GHCR

2. **deploy-staging** - 部署到预发环境
   - 依赖 build job
   - 拉取最新镜像
   - 部署到预发服务器
   - 运行烟雾测试

3. **deploy-production** - 部署到生产环境
   - 仅在打标签时触发
   - 依赖 build job
   - 部署到生产服务器
   - 运行烟雾测试
   - 发送 Slack 通知

4. **lint-and-security** - 代码检查和安全扫描
   - Ruff 代码检查
   - mypy 类型检查
   - TruffleHog 密钥扫描

## 部署前准备

### 1. 配置 GitHub Secrets

在 GitHub 仓库设置中添加以下 secrets：

| Secret 名称 | 说明 | 必需 |
|------------|------|------|
| `GITHUB_TOKEN` | GitHub 自动生成 | 否 |
| `SLACK_WEBHOOK_URL` | Slack webhook 用于通知 | 否 |

### 2. 配置环境变量

在 GitHub 仓库设置中添加以下环境变量：

| Variable 名称 | 说明 | 示例值 |
|--------------|------|--------|
| `DATABASE_URL` | 数据库连接URL | `postgresql://...` |
| `REDIS_URL` | Redis连接URL | `redis://...` |
| `OPENAI_API_KEY` | OpenAI API密钥 | `sk-...` |

### 3. 配置 Self-hosted Runners (可选)

如果使用自托管运行器，需要在服务器上配置 runner：

```bash
# 下载 runner
wget https://github.com/actions/runner/releases/download/v2.308.0/actions-runner-linux-x64-2.308.0.tar.gz

# 解压
tar xzf actions-runner-linux-x64-64-2.308.0.tar.gz

# 配置
./config.sh --url https://github.com/your-org/your-repo --token YOUR_TOKEN

# 运行
./run.sh
```

## 本地测试

### 使用 Docker Compose 本地部署

```bash
# 启动所有服务（生产环境）
docker-compose up -d

# 启动开发环境（带热重载）
docker-compose -f docker-compose.dev.yml up -d

# 查看日志
docker-compose logs -f

# 停止服务
docker-compose down
```

### 使用 Make 命令

```bash
# 安装依赖
make install

# 运行测试
make test

# 构建 Docker 镜像
make docker-build

# 启动 Docker 服务
make docker-up
```

## 分支策略

```
main        ───────────────────────► 生产环境
  │
develop    ───────────────────────► 预发环境
```

- **feature/***: 功能分支，开发完成后合并到 develop
- **develop**: 开发分支，测试通过后合并到 main
- **main**: 主分支，触发生产环境部署

## 版本发布

### 发布流程

1. 在 GitHub 仓库中创建新的 Release
   - 点击 "Releases" → "Draft a new release"
   - 选择标签版本（如 v1.0.0）
   - 填写发布说明

2. 或者使用命令行打标签

```bash
# 切换到 main 分支
git checkout main

# 拉取最新代码
git pull origin main

# 创建标签
git tag -a v1.0.0 -m "Release version 1.0.0"

# 推送标签
git push origin v1.0.0
```

### 版本号规则

使用语义化版本 (SemVer)：
- **MAJOR**: 不兼容的重大更改
- **MINOR**: 向后兼容的功能添加
- **PATCH**: 向后兼容的问题修复

## 故障排查

### CI/CD 问题

1. **测试失败**
   - 查看 GitHub Actions 日志
   - 确认环境变量是否正确设置
   - 检查依赖是否完整

2. **构建失败**
   - 检查 Dockerfile 语法
   - 确认 requirements.txt 是否正确
   - 查看构建日志

3. **部署失败**
   - 检查服务器连接
   - 确认 Docker 镜像是否成功推送
   - 查看部署日志

### Docker 问题

```bash
# 查看容器状态
docker ps -a

# 查看容器日志
docker logs <container_name>

# 重启容器
docker-compose restart <service_name>

# 重建容器
docker-compose up -d --force-recreate
```

## 参考文档

- [GitHub Actions 文档](https://docs.github.com/cn/actions)
- [Docker 文档](https://docs.docker.com/)
- [GitHub Container Registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)
