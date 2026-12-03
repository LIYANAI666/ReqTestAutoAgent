# ReqTestAutoAgent 简历项目介绍

---

## ReqTestAutoAgent — AI 驱动的测试用例智能生成平台

```
技术栈：Python/FastAPI + LangChain 1.x + Vue 3 + SQLite + Docker + Nginx + ECS｜2025.06‑2026.08
github.com/1497969431/ReqTestAutoAgent ｜ http://223.4.179.237:8080
```

- 构建 AI 测试用例生成平台，核心挑战是如何让不可靠的 LLM 产出可靠结果；初期直接调用 LLM 质量评分仅 65%，经反复定位缺陷（Prompt 设计、方法选择、Agent 协作等 5 类 50+ 个缺陷），迭代为程序化 7 种测试方法引擎负责组合穷举、AI 仅填充预期结果的确定性框架；基于 LangGraph StateGraph 编排 4 个 Agent 协作，3 轮迭代后质量评分提升至 88%，配合 Drift Detection 自动检测质量退化

- LangChain 性能优化：自研 compat.py 兼容层解决 0.x→1.x 大版本 API 破坏性变更；RunnableSequence 惰性执行 + asyncio.gather 并发调用，30 条用例从 150 秒降至 45 秒；Prompt Caching 命中率 60%，延迟降 40%；三层容错体系（JSON 修复→指数退避重试→规则引擎降级），确保 LLM 不可用时系统仍可用

- 全栈工程落地：SQLite WAL 模式 + QueuePool + 指数退避重试，锁冲突率 15%→0%；FastAPI 三层架构 + Unit of Work 事务管理 + user_id 多租户隔离；bcrypt 哈希 + 软删除 + 乐观锁 + 审计日志；前端 Vue3 + Pinia 按用户隔离缓存；Nginx 反向代理 + Docker + systemd 进程守护 + GitHub Actions CI/CD，部署于阿里云 ECS 公网可访问