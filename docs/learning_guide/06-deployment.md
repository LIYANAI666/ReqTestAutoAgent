# 06 - Docker + Nginx + ECS 部署：从零到一

---

## 一、这些是什么？

### Docker
把应用和它的所有依赖打包成一个**容器**，在任何机器上都能跑。解决"在我电脑上能跑"的问题。

```dockerfile
# Dockerfile 示例
FROM python:3.11-slim         # 基于 Python 3.11 轻量镜像
COPY . /app                   # 把代码复制进去
RUN pip install -r requirements.txt  # 安装依赖
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Nginx
一个**高性能的 Web 服务器和反向代理**。在项目里它做三件事：
1. 直接返回静态文件（Vue 打包后的 HTML/JS/CSS）
2. 把 `/api/*` 请求转发给后端 uvicorn
3. Gzip 压缩、安全头等

### ECS（阿里云弹性计算服务）
就是一台**云上的虚拟机**，可以 24 小时运行你的项目。

### uvicorn
Python 的 **ASGI 服务器**，运行 FastAPI 应用。类似 Java 的 Tomcat、Node.js 的 Express 内置服务器。

---

## 二、部署架构

```
用户浏览器
    │
    │ http://223.4.179.237:80
    ▼
┌─────────────────────────────┐
│  Nginx (端口 80)             │
│  - /assets/* → 直接返回文件   │
│  - /api/*   → 转发到 uvicorn │
│  - /*       → index.html    │  ← SPA 路由回退
│  - Gzip 压缩                 │
│  - 安全头 (X-Frame-Options)  │
└──────────┬──────────────────┘
           │ http://127.0.0.1:8000 (内网)
           ▼
┌─────────────────────────────┐
│  uvicorn (端口 8000)         │
│  - 仅监听 127.0.0.1         │  ← 外网不可直连，安全
│  - FastAPI 应用              │
└──────────┬──────────────────┘
           │
           ▼
┌─────────────────────────────┐
│  SQLite 数据库               │
│  data/test_agent.db         │
└─────────────────────────────┘
```

---

## 三、关键配置

### 3.1 Nginx 反向代理 [nginx.conf](file:///e:/ReqTestAutoAgent/nginx.conf)

```nginx
# API 反向代理
location /api/ {
    proxy_pass http://127.0.0.1:8000;      # 转发到后端
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;      # 传递真实客户端 IP
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_read_timeout 60s;                       # 超时 60 秒
}

# 静态资源缓存（30天）
location /assets/ {
    expires 30d;
    add_header Cache-Control "public, immutable";
}

# SPA 路由回退（Vue Router history 模式）
location / {
    try_files $uri $uri/ /index.html;  # 找不到文件就返回 index.html
}

# 安全头
add_header X-Frame-Options "SAMEORIGIN" always;          # 防点击劫持
add_header X-Content-Type-Options "nosniff" always;      # 防 MIME 嗅探
add_header X-XSS-Protection "1; mode=block" always;      # 防 XSS
```

**面试话术**："Nginx 的核心作用是反向代理。静态文件 Nginx 直接返回——C 语言写的，比 Python 快 10 倍。API 请求转发到 uvicorn，并传递真实客户端 IP。`try_files` 实现了 Vue Router history 模式的路由回退。"

### 3.2 Systemd 服务 [reqtest-api.service](file:///e:/ReqTestAutoAgent/deploy/reqtest-api.service)

```ini
[Unit]
Description=ReqTestAutoAgent API Service
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/opt/ReqTestAutoAgent
ExecStart=/opt/ReqTestAutoAgent/venv/bin/uvicorn api.main:app --host 127.0.0.1 --port 8000 --workers 4
Restart=always           # 崩溃后自动重启
RestartSec=5             # 等 5 秒再重启
StandardOutput=journal   # 日志输出到 systemd journal

[Install]
WantedBy=multi-user.target  # 开机自启
```

**面试话术**："用 systemd 管理进程，崩溃自动重启，开机自启。`--host 127.0.0.1` 让 uvicorn 只监听内网，外网只能通过 Nginx 访问——这是一个安全措施。"

### 3.3 GitHub Actions CI/CD

```yaml
# .github/workflows/deploy.yml
name: Deploy to ECS
on:
  push:
    branches: [main]

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Deploy to ECS
        uses: appleboy/ssh-action@v1.0.0
        with:
          host: ${{ secrets.ECS_HOST }}
          username: root
          key: ${{ secrets.ECS_SSH_KEY }}
          script: |
            cd /opt/ReqTestAutoAgent
            git pull
            systemctl restart reqtest-api
```

**面试话术**："push 代码到 main 分支 → GitHub Actions 自动 SSH 到 ECS → git pull 拉代码 → 重启服务。全自动化，不需要手动部署。"

---

## 四、面试官会怎么问？

### Q1: "Nginx 反向代理是什么？正向代理和反向代理有什么区别？"

**答**：
- **正向代理**：代理客户端。比如翻墙工具，你知道目标网站，但通过代理访问。
- **反向代理**：代理服务端。你访问 `http://223.4.179.237`，Nginx 帮你转发到 `127.0.0.1:8000`，你不知道后端实际在哪。

**一句话**：正向代理隐藏客户端，反向代理隐藏服务端。

### Q2: "为什么 uvicorn 只监听 127.0.0.1？"

**答**：安全考虑。监听 `127.0.0.1` 意味着只有本机可以访问。如果监听 `0.0.0.0`，外网可以直接连 uvicorn，绕过 Nginx 的安全头、限流等保护。生产环境应该让 Nginx 作为唯一入口。

### Q3: "Docker 和直接部署有什么区别？"

**答**：Docker 的好处是**环境一致性**。直接部署时，ECS 上需要 Python 3.11、各种系统依赖，换一台机器又要重新配。Docker 把所有依赖打包进镜像，任何机器上 `docker run` 就能跑。

本项目目前是直接部署（因为调试方便），但 Dockerfile 已经写好了，随时可以切换。

### Q4: "你的 CI/CD 流水线怎么设计的？"

**答**：GitHub Actions 监听 main 分支的 push 事件 → 自动 SSH 到 ECS → git pull → 重启服务。简单但有效。后续可以加：代码 lint 检查 → 跑测试 → 构建 Docker 镜像 → 部署。

### Q5: "怎么保证部署不中断服务？"

**答**：目前是简单重启，有 5-10 秒的停机时间。如果要零停机部署，可以：
1. 启动新版本 uvicorn（不同端口，如 8001）
2. Nginx 平滑切换到新端口
3. 停掉旧版本

这叫**蓝绿部署**或**滚动更新**，是这个项目后续的改进方向。

---

## 五、自查清单

- [ ] 正向代理和反向代理的区别？

  - 正向代理：代理客户端，服务端不知道真实用户是谁。例如VPN，服务器看到的是代理节点的地址，隐藏客户端身份。
  - 反向代理：代理服务端，用户不知道后端真实服务地址，用户只访问Nginx地址，Nginx转发请求到后端uvicorn，隐藏后端服务。

  一句话总结：正向代理隐藏客户端；反向代理隐藏服务端。我的项目Nginx就是反向代理。

- [ ] Nginx 在你的项目里做了什么？

  1. 反向代理：把 /api/* 接口请求转发给本机uvicorn FastAPI后端；
  2. 静态资源服务：直接返回Vue打包后的html、js、css静态资源，Nginx是C实现，处理静态文件性能远高于Python服务；
  3. SPA路由支持：通过 try_files 实现Vue‑router history模式路由回退；
  4. 添加响应安全请求头，防范XSS、点击劫持等攻击；
  5. 开启gzip压缩，减少传输流量；配置资源缓存，提升前端页面加载速度；
  6. 设置代理超时时间，控制后端接口请求超时。

- [ ] `try_files $uri $uri/ /index.html` 是什么意思？

  答：专门解决Vue Router history模式的问题。

  1.  $uri ：优先去磁盘找用户请求的真实静态文件，文件存在直接返回；
  2.  $uri/ ：如果是目录，尝试访问目录；
  3.  上面两个都找不到，就返回 /index.html 。

  SPA单页应用，路由由前端JS控制，刷新浏览器后端找不到路由对应的文件，就返回index.html，由前端接管路由渲染页面。

  如果不配置，刷新页面就会404。

- [ ] 为什么 uvicorn 只监听 127.0.0.1 而不是 0.0.0.0？

  答：安全层面考虑。

  -  127.0.0.1 仅本机内部可以访问，外网无法直接访问uvicorn服务；所有外部请求必须经过Nginx。
  -  如果监听 0.0.0.0 ，公网可以直接访问uvicorn，会绕过Nginx的安全头、超时控制、流量管控等防护逻辑，带来安全风险。
    生产环境，Nginx作为唯一对外入口。

- [ ] Docker 的核心概念？（镜像、容器、Dockerfile）

  1. Dockerfile：构建镜像的脚本文件，定义基础镜像、拷贝代码、安装依赖、启动命令；
  2. 镜像(image)：只读模板，打包好代码、运行时、依赖的环境包；
  3. 容器(container)：镜像运行起来的实例，读写运行环境；一个镜像可以启动多个容器。

  本项目已经编写好Dockerfile，目前服务器使用原生venv虚拟环境部署，方便调试；后续可以直接切换docker部署，解决环境不一致问题。

- [ ] systemd 是什么？你的服务配置了哪些参数？

  systemd是Linux系统的系统服务管理器，可以管理后台进程，实现进程开机自启、崩溃自动重启、日志收集。

  我的 reqtest-api.service 关键配置：

  1.  After=network.target ：网络就绪之后再启动服务；
  2.  User=www-data 使用普通用户运行进程，不用root，提升安全；
  3.  ExecStart ：启动uvicorn命令，4个worker，仅监听127.0.0.1；
  4.  Restart=always ：程序异常崩溃自动重启； RestartSec=5 崩溃后等待5秒再重启；
  5.  StandardOutput=journal 日志交给journald管理；
  6.  WantedBy=multi-user.target 服务器开机自动启动该服务。

- [ ] GitHub Actions 的 CI/CD 流程？

  监听main分支git push事件触发流水线；runner启动ubuntu虚拟机，拉取代码；通过ssh-action密钥登录阿里云ECS；服务器执行git pull拉取最新代码；执行systemctl重启后端服务完成发布。

  目前是简易CI/CD，后续可以拓展：增加代码lint、单元测试执行，测试通过之后再部署；也可以构建docker镜像推送镜像仓库，服务器拉取镜像更新。

- [ ] 怎么实现零停机部署？

  答：当前版本直接重启systemd服务，会有几秒服务中断。
  可以使用蓝绿部署实现零停机：

  1. 启动新版本后端uvicorn，监听新端口，例如8001；
  2. Nginx平滑更新配置，流量切到新版本服务；
  3. 验证新版本运行正常，关闭旧版本8000端口服务。

  也可以用滚动更新，多实例逐步替换，不全部一次性重启。这是本项目后续优化方向。

  模拟面试官深度追问

  面试官：Nginx配置里面 proxy_set_header X‑Real‑IP $remote_addr 这个配置有什么作用？不配置会出现什么问题？
  回答：
  把用户真实客户端IP传递给后端FastAPI。如果不配置，后端拿到的请求IP永远是127.0.0.1(Nginx本地地址)，拿不到真实用户IP。项目做日志记录、登录限流、IP统计都需要真实客户端IP。

  面试官：uvicorn的workers参数，你配置4个worker，workers数量怎么选择？
  回答：worker是工作进程，处理请求。一般CPU核心数 *2~4。我的ECS是2核实例，设置4个worker。注意uvicorn是ASGI服务，worker多进程 + 内部协程处理IO密集任务。不可以设置过大，会抢占服务器内存。

  面试官：systemd的Restart=always，什么情况不会重启？
  回答：只有进程正常退出（exit 0）不会重启；异常崩溃、被kill杀死都会自动重启。如果代码一启动直接报错闪退，会反复5秒循环重启，可以看journalctl日志排查问题。

  面试官：CI/CD现在直接ssh上去git pull重启服务，这个方案有什么缺陷？
  回答：

  1. 重启期间服务短暂不可用；
  2. 如果代码拉取之后，新版本代码直接报错，线上直接坏掉，没有回滚机制；
  3. 没有流水线校验，没有跑单元测试，坏代码直接上线。
    优化：增加单元测试步骤；保留旧版本，支持一键回滚；引入蓝绿部署消除停机窗口。

  面试官：Docker相比systemd部署有什么劣势，为什么你项目暂时没有上docker？
  回答：
  Docker优点环境一致性；缺点调试麻烦，容器内日志、数据库文件挂载需要处理；sqlite的db文件要做数据卷挂载，否则容器销毁数据丢失。我项目前期迭代频繁，直接服务器虚拟环境调试更方便，Dockerfile预先写好，后期业务稳定再切换容器化。

  面试官：SPA的try_files方案有什么弊端？
  回答：所有不存在后端路由的请求，全部返回index.html。后端接口404不会走到这里，因为/api/已经单独location匹配；但是静态资源如果文件名写错，也返回html，不会返回404，排查问题会有一点迷惑，需要开发注意路径。

  面试官：Nginx的gzip压缩开启对哪些类型资源生效？哪些不建议压缩？
  回答：文本类html/js/css/json开启gzip，减少网络传输大小；图片、jpg/png已经压缩过，不要再开启gzip，浪费CPU，收益很低。

  面试官：线上怎么查看你的systemd服务运行日志？
  回答：使用 journalctl -u reqtest-api.service 查看日志；加 ‑f 实时跟踪日志；可以配合时间过滤排查线上报错。