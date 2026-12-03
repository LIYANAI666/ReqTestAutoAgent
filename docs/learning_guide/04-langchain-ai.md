# 04 - LangChain 多 Agent + AI：从零到一

> 这是面试中**最容易被深挖**的部分，因为涉及 AI/LLM，面试官会觉得有技术含量。

---

## 一、这是什么？

### LangChain
一个 **LLM 应用开发框架**。它的核心价值是：**把对 LLM 的调用，从"写 prompt 字符串"变成"搭积木"**。

```python
# 不用 LangChain：手写 prompt + 手写 HTTP 请求
prompt = f"分析以下需求：{requirement}"
response = requests.post("https://api.openai.com/v1/chat/completions", ...)

# 用 LangChain：链式调用，自动管理上下文
from langchain.prompts import ChatPromptTemplate
from langchain.chains import LLMChain

prompt = ChatPromptTemplate.from_template("分析以下需求：{requirement}")
chain = prompt | llm  # 管道操作符，类似 Unix 的 |
result = chain.invoke({"requirement": "用户登录功能"})
```

### LangGraph
LangChain 的**状态机扩展**。当你有多个 Agent 需要按照流程协作时，LangGraph 帮你管理**状态流转和条件路由**。

```python
# 不用 LangGraph：手动写 if/else 控制流程
result1 = agent1.run(input)
if result1["status"] == "ok":
    result2 = agent2.run(result1["data"])
else:
    result2 = agent3.run(result1["data"])

# 用 LangGraph：声明式定义状态图
graph = StateGraph(WorkflowState)
graph.add_node("analyze", analyze_agent)   # 节点1：需求分析
graph.add_node("generate", generate_agent)  # 节点2：用例生成
graph.add_node("review", review_agent)      # 节点3：质量审查
graph.add_edge("analyze", "generate")       # 1 → 2
graph.add_conditional_edges("generate", decide_next, {
    "pass": "done",     # 质量合格 → 结束
    "fail": "review"    # 质量不合格 → 审查
})
```

---

## 二、为什么选 LangChain？

| 对比 | LangChain | 原生 OpenAI SDK | 自研 |
|------|-----------|----------------|------|
| Prompt 管理 | 模板化，支持变量 | 手写字符串 | 需自己封装 |
| 链式调用 | 内置 | 需手写 | 需自己实现 |
| 工具集成 | 向量数据库、搜索等 | 无 | 需自己对接 |
| 学习曲线 | 中高 | 低 | 低（但维护成本高） |
| 灵活性 | 中 | 高 | 最高 |

**选 LangChain 的原因**：项目需要多个 Agent 协作、Prompt 模板管理、向量搜索，LangChain 提供了开箱即用的能力，不用从零造轮子。

---

## 三、项目里怎么用的？

### 3.1 多 Agent 架构 [workflow.py](file:///e:/ReqTestAutoAgent/orchestrator/api/routes/workflow.py)

```
用户上传需求文档
      │
      ▼
┌─────────────┐
│ 需求分析Agent │  ← 从8个维度分析需求（功能点、输入字段、业务规则、异常场景...）
└──────┬──────┘
       │ 结构化需求 JSON
       ▼
┌─────────────┐
│ 用例生成Agent │  ← 用7种测试方法生成测试用例
└──────┬──────┘
       │ 测试用例列表
       ▼
┌─────────────┐
│ 质量审查Agent │  ← 评估覆盖率、检查边界值、识别遗漏
└──────┬──────┘
       │ 质量评分
       ▼
   ┌───┴───┐
   │ ≥ 80% │──→ 输出结果
   │ < 80% │──→ 回到用例生成Agent（迭代优化）
   └───────┘
       │
       ▼
┌─────────────┐
│ Bug关联Agent │  ← 在历史Bug库中搜索相似问题，补充异常场景
└─────────────┘
```

**面试话术**："我设计了 4 个 Agent，每个有明确的职责边界。需求分析 Agent 负责理解需求，用例生成 Agent 负责产出测试用例，质量审查 Agent 负责评估和反馈，Bug 关联 Agent 负责从历史 Bug 中学习。它们通过 LangGraph StateGraph 编排，共享一个状态字典，按条件路由到下一个 Agent。"

### 3.2 LangChain 1.x 兼容层 [compat.py](file:///e:/ReqTestAutoAgent/integrations/llm/compat.py)

LangChain 从 0.x 升级到 1.x 时，API 发生了破坏性变化。我写了兼容层来解决：

```python
# 问题：LangChain 1.x 把 Chain 改成了 RunnableSequence
# 旧代码：chain = LLMChain(llm=llm, prompt=prompt)
# 新代码：chain = prompt | llm

# 我的兼容层
def create_chain(llm, prompt_template):
    """统一接口，内部处理版本差异"""
    try:
        # LangChain 1.x 方式
        return prompt_template | llm
    except:
        # 降级到 0.x 方式
        return LLMChain(llm=llm, prompt=prompt_template)
```

**面试话术**："LangChain 1.x 最大的变化是引入了 LCEL（LangChain Expression Language），用管道操作符 `|` 取代了 LLMChain 类。我写了一个兼容层，统一了新旧 API 的调用方式，这样后续升级框架时不需要改业务代码。"

### 3.3 异步并发优化

```python
import asyncio

async def batch_generate(requirements: List[str]) -> List[TestCase]:
    """批量生成测试用例，并发调用 LLM"""
    tasks = []
    semaphore = asyncio.Semaphore(5)  # 令牌桶限流，最多5个并发

    async def generate_one(req):
        async with semaphore:
            return await chain.ainvoke({"requirement": req})

    tasks = [generate_one(req) for req in requirements]
    return await asyncio.gather(*tasks)
    # 30条用例：150秒 → 45秒
```

**面试话术**："用 `asyncio.gather()` 并发调用 LLM，配合 `Semaphore` 做令牌桶限流——防止超过 API 的 Rate Limit。30 条用例从串行的 150 秒降到 45 秒。"

### 3.4 LLM 容错 + 降级

```python
def generate_with_fallback(requirement: str) -> List[TestCase]:
    """LLM 调用失败时，降级到规则引擎"""
    try:
        # 尝试 3 次（带重试）
        for attempt in range(3):
            try:
                result = chain.invoke({"requirement": requirement})
                return parse_llm_result(result)
            except Exception as e:
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)  # 指数退避

    except Exception:
        # LLM 完全不可用 → 规则引擎降级
        logger.warning("LLM 不可用，降级到规则引擎")
        return rule_based_generate(requirement)
```

**面试话术**："我做了三层容错：JSON 解析容错（正则提取 → 格式修复 → 重试强化）、LLM 调用重试（指数退避，最多 3 次）、规则引擎降级（LLM 完全不可用时用关键词匹配）。确保系统在 AI 不稳定时仍然可用。"

### 3.5 Prompt Caching（提示词缓存）

```python
# 相同需求的 hash 值一样 → 直接用缓存结果，不调 LLM
import hashlib

def get_or_generate(requirement: str) -> List[TestCase]:
    req_hash = hashlib.md5(requirement.encode()).hexdigest()

    # 查缓存
    cached = cache.get(f"prompt:{req_hash}")
    if cached:
        return cached  # 命中缓存，省一次 LLM 调用

    # 缓存未命中 → 调 LLM
    result = chain.invoke({"requirement": requirement})
    cache.set(f"prompt:{req_hash}", result, ttl=3600)
    return result
```

**面试话术**："对需求文本做 MD5，相同需求直接返回缓存结果。这样当用户反复修改需求后回退到之前的版本时，不需要重新调 LLM。缓存命中率约 60%，延迟降低 40%。"

---

## 四、面试官会怎么问？

### Q1: "LangChain 在你这项目里到底做了什么？不用 LangChain 行不行？"

**答**：可以不用，但会更麻烦。LangChain 帮我做了三件事：
1. **Prompt 模板管理**：不用手写字符串拼接，变量自动注入
2. **链式调用**：`prompt | llm | output_parser` 管道式组合，代码更清晰
3. **向量存储集成**：FAISS 的开箱即用封装

如果不用 LangChain，我需要自己写 Prompt 模板引擎、自己封装 OpenAI API 调用、自己对接 FAISS——不是不能做，但会多几千行代码。

### Q2: "LangChain 的链式调用和普通函数调用有什么区别？"

**答**：链式调用（LCEL）的核心是**惰性执行**和**自动并行**。

```python
# 普通函数：立即执行
result = step3(step2(step1(input)))

# LangChain LCEL：声明式定义，invoke 时才执行
chain = step1 | step2 | step3
result = chain.invoke(input)
```

好处是 LangChain 可以在 invoke 时自动优化——比如 step2 和 step3 没有依赖关系的部分可以并行执行。

### Q3: "你的多 Agent 之间怎么通信的？"

**答**：通过 **LangGraph 的共享状态字典**。每个 Agent 从 State 中读取输入，处理后写回 State。下一个 Agent 从 State 中读取上游的输出。

```python
class WorkflowState(TypedDict):
    requirement: str        # 原始需求
    analysis: dict          # 需求分析 Agent 的输出
    test_cases: list        # 用例生成 Agent 的输出
    quality_score: float    # 质量审查 Agent 的输出
    iteration: int          # 当前迭代次数
```

### Q4: "LangChain 1.x 迁移你踩了什么坑？"

**答**：三个坑：
1. **链式 API 变化**：`LLMChain` 类被废弃，改成 `prompt | llm` 管道操作符，所有旧代码都要改
2. **回调机制重写**：`CallbackHandler` 接口变了，Observability 追踪代码需要重写
3. **Pydantic v2 适配**：LangChain 1.x 依赖 Pydantic v2，一些 v1 的数据模型需要迁移

### Q5: "LLM 调用失败了怎么办？你的降级策略是什么？"

**答**：三层降级：
1. **JSON 解析容错**：LLM 返回的 JSON 可能格式不对，先用正则提取，再尝试修复，再让 LLM 重试
2. **指数退避重试**：网络错误等临时故障，重试 3 次，间隔 1s/2s/4s
3. **规则引擎兜底**：LLM 完全不可用时，用关键词匹配 + 预定义模板生成测试用例。虽然质量不如 LLM，但系统不会挂

### Q6: "你怎么保证 LLM 生成的测试用例质量？"

**答**：三个机制：
1. **质量审查 Agent**：自动评估覆盖率、边界值覆盖、异常场景覆盖，评分 < 80% 自动重试
2. **三次迭代优化**：广度覆盖 → 深度优化 → 精炼完善，每轮收集用户反馈
3. **Drift Detection**：每次部署后用 50 条标准需求跑一遍，质量下降超 5% 触发告警

---

## 五、自查清单

- [ ] LangChain 是什么？解决了什么问题？

  LangChain 是LLM 应用开发框架，核心是把原生零散的 LLM 调用，从手写 Prompt、手写接口请求的原始方式，改成模块化、组件化、链式搭积木开发。

  解决的核心问题四点：

  1. 解决原生 SDK Prompt 混乱、无法模板复用的问题
  2. 解决多步骤 AI 任务无法链式编排的问题
  3. 解决 LLM 无法对接向量库、工具、记忆、状态管理的问题
  4. 解决复杂 AI 业务代码冗余、可维护性差的问题

- [ ] LCEL（LangChain Expression Language）是什么？

  LCEL 是 LangChain 1.x 推出的声明式链式表达式语法，核心是用管道符  |  组装可运行组件（Prompt、LLM、解析器）。

  核心特点：

  1. 惰性执行：仅定义链路，调用  invoke/ainvoke  才真正执行
  2. 天然支持异步、并发、重试、回调
  3. 替代旧版本 LLMChain 类，代码更简洁、可组合性更强

- [ ] 你的项目里用了几个 Agent？每个做什么？

  1. 需求分析Agent：从功能点、输入输出、业务规则、异常场景等8个维度，把非结构化需求文档，解析成结构化 JSON 需求
  2. 用例生成Agent：基于结构化需求，通过7种测试方法批量生成完整测试用例
  3. 质量审查Agent：校验用例覆盖率、边界值、异常场景完整性，给出质量评分，判定是否需要迭代重写
  4. Bug关联Agent：检索历史Bug库，匹配相似缺陷，补充遗漏的异常测试场景

- [ ] Agent 之间怎么通信和协作？

  基于 LangGraph 全局共享 State 状态字典 实现通信与流转：

  1. 所有 Agent 共用同一个自定义状态结构体，包含原始需求、分析结果、测试用例、质量分数、迭代次数等字段
  2. 上游 Agent 处理完成后，把结果写入全局 State
  3. 下游 Agent 从 State 读取数据，无需参数手动传递
  4. 通过条件边、普通边实现自动化流程流转、失败回滚、迭代重试

- [ ] LangChain 1.x 迁移你遇到了什么问题？

  项目升级 1.x 踩坑三点，并且手写兼容层解决：

  1. API 破坏性变更：废弃  LLMChain  类，强制使用 LCEL 管道写法，旧业务代码全部不兼容
  2. 回调监控体系重构：CallbackHandler 接口改动，日志、链路追踪逻辑失效
  3. 依赖版本升级：强制依赖 Pydantic v2，原有 v2 数据模型需要适配改造

- [ ] 你怎么处理 LLM 调用失败？

  搭建三层容错降级架构，保证系统高可用：

  1. 格式容错：LLM 返回 JSON 格式错乱时，正则提取有效内容、自动修复格式、重试生成
  2. 网络容错：指数退避重试机制，最多重试3次，间隔1s/2s/4s，解决瞬时网络波动、API 限流
  3. 业务降级：LLM 服务完全不可用时，自动降级为规则引擎+关键词匹配+预设模板生成用例，保障功能可用

- [ ] Prompt Caching 是什么？你怎么实现的？

  是针对重复 AI 请求的性能&成本优化方案。

  实现方式：

  1. 对用户原始需求文本做 MD5 哈希生成唯一 key
  2. 请求前优先查询缓存，命中直接返回历史结果，不调用 LLM
  3. 未命中才执行 AI 生成，并缓存结果，设置1小时过期时间

  收益：缓存命中率60%，大幅降低 Token 消耗、减少接口延迟40%，解决用户反复修改回退需求的重复生成问题。

- [ ] 怎么保证 LLM 生成内容的质量？

  四层质量保障机制，解决 AI 输出不稳定、漏场景、覆盖率低的问题：

  1. 专职审查 Agent：量化评分（覆盖率、边界值、异常场景），分数＜80% 自动迭代重生成

  2. 多轮迭代优化：广度生成→深度补全→精炼校验三轮迭代

  3. 历史 Bug 补强：Bug 关联 Agent 基于历史缺陷，补充人工容易遗漏的异常用例

  4. 线上漂移检测：固定标准测试集回归，质量下降超5%自动告警

     Q1：不用 LangChain 和 LangGraph，你的项目能实现吗？缺点是什么？

     可以纯原生 SDK + 手写代码实现，但工程质量和扩展性极差：

     1. 需要自己手写 Prompt 模板管理、字符串变量注入逻辑
     2. 需要手动写大量 if/else、循环、状态存储，维护多 Agent 流转
     3. 需要自己封装异步并发、重试、缓存、降级逻辑
     4. 无法快速对接向量检索、工具调用等生态

     总结：不用框架就是纯硬编码，代码臃肿、容错差、后续新增 Agent 成本极高，LangChain 帮我屏蔽了底层基建，只专注业务逻辑开发。

     Q2：LCEL 链式调用 和 普通函数嵌套调用的区别？

     1. 执行机制不同：普通函数立即执行；LCEL 是声明式、惰性执行，只定义链路，调用 invoke 才运行
     2. 能力不同：LCEL 自带并发、重试、缓存、回调、日志追踪，原生函数需要自己全部手写
     3. 可优化性不同：LangChain 可自动对无依赖节点做并行优化，普通嵌套无法做到

     Q3：多Agent 为什么不用多线程/多进程通信，要用 LangGraph？

     1. 本项目是有顺序、有分支、有循环迭代的业务工作流，不是纯并行任务
     2. 多线程适合独立任务，无法做条件路由、状态持久化、失败重试、流程回溯
     3. LangGraph 是专门为 Agent 工作流设计的状态机，天然支持循环、分支、迭代，是 AI 多智能体协作的标准方案

     Q4：项目的并发优化怎么做的？核心作用？

     使用  asyncio  异步并发 + 信号量 Semaphore 限流：

     1. 批量需求生成时，统一封装异步任务
     2. 设置最大5个并发，防止触发 LLM 接口 RateLimit 限流
     3. 通过  asyncio.gather  批量调度执行

     效果：30条测试用例生成耗时从150s 压缩至 45s，性能提升3倍。

     Q5：你的兼容层具体解决了什么核心痛点？

     解决 LangChain 版本迭代破坏性升级问题：

     1. 上层业务代码完全不用改动
     2. 自动适配 0.x 旧版 LLMChain 和 1.x LCEL 管道语法
     3. 后续框架持续升级，只需要维护底层兼容层，业务零侵入

     Q6：多Agent 架构的优势是什么？为什么不写成单Agent？

     1. 职责单一解耦：每个 Agent 只做一件事，定位清晰，便于调试、迭代、单独优化
     2. 可复用可插拔：任意 Agent 可以单独替换、新增、删除，比如单独升级用例生成逻辑
     3. 质量可控：单独的审查 Agent 专门做校验，单 Agent 无法实现自我审核迭代
     4. 流程标准化：状态机流转固定，比单 Agent 杂乱 Prompt 逻辑更稳定

     Q7：Prompt 缓存的优缺点和适用场景？

     优点：降本、提速、减少 LLM 压力
     缺点：有过期时间，新需求场景无法缓存
     适用场景：用户反复编辑、撤回、重复提交的通用需求，完美适配项目业务场景

     Q8：AI 生成用例质量不稳定，你是怎么兜底的？

     双层兜底：

     1. 智能兜底：低分自动迭代重生成，AI 自我修正
     2. 人工兜底：规则引擎降级，保证极端情况下功能可用
       从「AI随缘输出」变成「可量化、可管控、可兜底」的工业级能力。

      
