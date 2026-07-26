# 外部系统集成

与外部服务和工具的集成模块。

## LLM 集成 (llm/)

与大语言模型的集成，基于 LangChain。

| 文件 | 说明 |
|------|------|
| langchain_client.py | LangChain客户端 |
| chains.py | 链式调用定义 |
| prompts.py | 提示词模板 |

## 向量存储 (vector_store/)

向量数据库集成，用于语义搜索。

| 文件 | 说明 |
|------|------|
| faiss_store.py | FAISS向量存储 |
| chroma_store.py | Chroma向量存储 |
| manager.py | 存储管理器 |

## 配置

在 `.env` 文件中配置：
```env
# LLM配置
LLM_API_KEY=your-api-key
LLM_MODEL=gpt-3.5-turbo

# 向量存储
FAISS_INDEX_PATH=data/vector_index
```
