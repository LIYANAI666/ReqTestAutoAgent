# ReqTestAutoAgent 面试深挖100问 - Part 2: AI/LLM集成与Prompt Engineering

---

### Q11: 为什么选择 LangChain 而不是直接调用 OpenAI SDK？⭐⭐⭐

**具体案例：** 项目中需要同时使用 ChatOpenAI（对话生成）和 OpenAIEmbeddings（文本向量化），还要管理 Prompt 模板、Chain 编排、Token 计数。LangChain 提供了统一接口、Chain 编排和 Token 回调追踪。

**技术细节：** LangChain 的三个核心价值：
1. 统一接口：`ChatOpenAI` 和 `OpenAIEmbeddings` 使用相同的配置模式
2. Chain 编排：`LLMChain` 将 Prompt + LLM 组合成可复用的单元
3. Token 回调：`get_openai_callback()` 自动追踪每次调用的 token 消耗

**思考过程：** 对于需要 Prompt 管理 + Chain 编排 + 向量存储的项目，LangChain 的收益大于风险。但对简单的单次 LLM 调用，直接用 SDK 更稳。

**总结升华：** 选择框架的标准不是"功能多不多"，而是"它帮你省掉的代码，是否值得你承担的版本风险"。

---

### Q12: LangChain 1.x 和 0.x 的 API 差异很大，你具体遇到了哪些迁移问题？⭐⭐⭐

**具体案例：** 部署到 ECS 时，`pip install langchain` 自动安装了 1.3.14 版本，导致 4 个 `ModuleNotFoundError`：
1. `langchain.schema` → 不存在
2. `langchain.prompts` → 不存在
3. `langchain.chains` → 不存在
4. `langchain_community` → 需要单独安装

**技术细节：** 迁移对照表：
| 旧 API | 新 API | 迁移方式 |
|--------|--------|----------|
| `langchain.schema.HumanMessage` | `langchain_core.messages.HumanMessage` | 修改导入路径 |
| `langchain.prompts.PromptTemplate` | `langchain_core.prompts.PromptTemplate` | 修改导入路径 |
| `langchain.chains.LLMChain` | 已移除 | 创建 compat.py 兼容层 |
| `langchain_community` | 独立包 | pip install langchain-community |

**思考过程：** 最棘手的是 LLMChain 的移除。LangChain 1.x 推荐用 `prompt | llm` 的 RunnableSequence 语法。但我选择写兼容层而不是重构——项目中有 4 个文件依赖 LLMChain，重构风险太大。

**总结升华：** 第三方库大版本升级是软件工程的经典难题。我的策略是"拥抱变化但不被变化裹挟"——兼容层作为缓冲。

---

### Q13: 你的 Prompt 模板是怎么设计的？⭐⭐⭐

**具体案例：** 需求分析的 Prompt 模板经历了三次迭代：
- V1："请分析以下需求" → 输出格式不稳定，JSON 经常不完整
- V2：添加了详细的 JSON Schema 约束 → 输出格式稳定了，但质量参差不齐
- V3：添加了角色设定 + 思维链引导 + Few-shot 示例 → 质量和格式都满足要求

**技术细节：** V3 版 Prompt 结构：角色设定（资深测试架构师）+ 8 维度分析 + JSON Schema 约束 + Few-shot 示例。通过 `PromptManager` 统一管理所有 Prompt 模板。

**思考过程：** Prompt 设计的核心是"给 LLM 足够的上下文和约束"。三要素：角色设定、任务分解、输出格式。缺少任何一个，输出质量都会下降。

**总结升华：** Prompt Engineering 不是玄学，是工程。好的 Prompt 像好的 API 设计——明确的输入、清晰的输出格式。

---

### Q14: LLM 返回的 JSON 格式不稳定怎么办？⭐⭐⭐

**具体案例：** LLM 有时返回的 JSON 被 Markdown 代码块包裹，有时多一个逗号，有时字段名不一致。直接 `json.loads()` 会抛异常。

**技术细节：** 三层容错机制：
1. 正则提取 JSON 块：`re.search(r'\{[\s\S]*\}|\[[\s\S]*\]', response)`
2. 修复常见格式问题：`replace("'", '"').rstrip(',')`
3. 重试 + 强化 Prompt：失败时增强 Prompt 约束后重试

**思考过程：** 最初只做第一层容错，但约 10% 的请求仍然失败。分析失败样本后发现主要原因是 LLM 在数组/对象末尾多加了逗号。第二层容错解决了这个问题。

**总结升华：** 调用 LLM 应该像调用不可靠的第三方 API——永远不要假设输出格式正确。防御性编程三原则：预期正确格式、容错常见错误、失败时优雅降级。

---

### Q15: 如果 LLM API 挂了，你的系统会怎么处理？⭐⭐⭐

**具体案例：** 在需求分析功能中，如果 LLM API 不可用，系统切换到规则引擎降级模式——基于关键词匹配和正则表达式提取需求中的功能点、输入字段和异常场景。

**技术细节：** 降级模式在 `DeepAnalyzerAgent` 中实现——通过 `llm_available` 标志位判断，LLM 不可用时自动切换到 `_rule_based_analyze()` 方法。规则引擎能提取基本功能点，但质量不如 LLM。

**思考过程：** 这个设计来自一次生产事故——OpenAI API 全球宕机 3 小时，用户完全无法使用。后来加了降级模式，虽然质量下降，但至少不会完全不可用。

**总结升华：** 任何依赖外部服务的系统，都应该有降级策略。好的降级策略让系统在 AI 不可用时仍然可用（graceful degradation），而不是完全不可用（catastrophic failure）。

---

### Q16: 向量存储在你的项目里具体存了什么？怎么用的？⭐⭐⭐

**具体案例：** 用户上传需求文档后，系统自动搜索历史库中是否有相似需求，如果有，直接复用相关的测试用例，减少重复劳动。

**技术细节：** 使用 FAISS + OpenAIEmbeddings 实现语义搜索。需求文本 → 1536 维向量 → 存入 FAISS 索引 → 新需求查询时计算余弦相似度 → 返回 Top 5 相似需求。

**思考过程：** 最初用关键词匹配（TF-IDF），但"用户登录"和"用户认证"字面上不相似但语义上相关。改用 embedding 向量后，语义相似度搜索准确率大幅提升。

**总结升华：** 向量搜索和传统搜索的区别：传统搜索找"字面相同"，向量搜索找"语义相近"。在测试用例复用场景中，语义相近比字面相同更有价值。

---

### Q17: 为什么选 FAISS 而不是 ChromaDB 或 Milvus？⭐⭐⭐

**具体案例：** 项目部署在 1.6GB 内存的 ECS 上，需要向量数据库。评估了三个方案：

| 方案 | 内存占用 | 部署复杂度 | 适用规模 |
|------|---------|-----------|---------|
| FAISS | ~50MB | 极低（pip install） | <100万 |
| ChromaDB | ~200MB | 中（需要独立进程） | <1000万 |
| Milvus | ~1GB+ | 高（需要 etcd + MinIO） | 亿级 |

**技术细节：** FAISS 是 Facebook 开源的 C++ 向量搜索库，Python 封装。不提供持久化，需自己管理序列化——在 `lifespan` 中实现启动时加载、关闭时保存。

**思考过程：** 选型的核心约束是"1.6GB 内存"。Milvus 需要至少 1GB，会挤压应用可用内存。FAISS 的 in-process 模式不需要额外进程，完美匹配资源受限场景。

**总结升华：** 技术选型不是"哪个最好"，而是"哪个最适合当前场景"。FAISS 在功能上不如 Milvus 丰富，但在资源受限场景下是最优解。

---

### Q18: 你怎么评估 AI 生成的测试用例质量？⭐⭐⭐

**具体案例：** 三维评估体系：
1. 完整性：用例是否覆盖了需求中的所有功能点
2. 准确性：用例的步骤和预期结果是否正确（随机抽样 10% 人工审核）
3. 覆盖率：测试方法是否被正确应用

**技术细节：** 在 `iteration_service.py` 中实现自动评分——需求覆盖率、方法多样性、场景比例三维度打分，加权平均得出总分。

**思考过程：** 最初只看"生成了多少条用例"，但数量不等于质量。后来引入了"需求覆盖率"指标，发现 LLM 倾向生成正向用例，忽略异常场景。在 Prompt 中显式要求"至少 2 个异常场景"后，质量显著提升。

**总结升华：** 评估 AI 输出的质量，不能只看 AI 自己的输出，要回到业务目标。量化指标是手段，不是目的。

---

### Q19: 你用了哪些 LLM 降级策略？⭐⭐⭐

**具体案例：** 三层降级策略：
1. API 超时降级（5 秒超时 → 切换到规则引擎）
2. API Key 未配置降级（启动时检测 → 标记 llm=not_configured，功能可用但无 AI 增强）
3. API 返回格式错误降级（JSON 解析失败 3 次 → 返回原始文本 + 标记"解析失败"）

**思考过程：** 降级策略的设计原则是"区分 essential 和 optional"。测试用例生成是 essential——即使没有 AI，规则引擎也能生成基本用例。AI 增强是 optional——锦上添花。所以 LLM 不可用时，系统状态是 "degraded" 而非 "unhealthy"。

**总结升华：** 降级策略决定了系统的韧性。好的降级策略让用户感知不到外部依赖的故障。

---

### Q20: 你怎么控制 LLM 的 Token 消耗？⭐⭐⭐

**具体案例：** 三层优化：
1. 缓存机制：相同需求文本的 hash 值存入 Redis，命中缓存直接返回
2. Token 预估：发送前估算 token 数量，超过阈值（4000 tokens）则截断或分片
3. 费用追踪：每次调用通过 `get_openai_callback()` 记录 token 消耗和费用

**思考过程：** 最初没有做 Token 控制，一个 5000 字的需求文档直接发送给 LLM，消耗了 8000 tokens。后来加了分片策略——长文档按段落拆分，每段独立分析，最后合并结果。总成本反而更低。

**总结升华：** AI 应用的成本控制要从设计阶段开始。三个原则：缓存优先、分片处理、费用可见。