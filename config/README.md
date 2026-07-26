# 配置管理 (Config)

应用配置和环境变量管理。

## 配置文件

| 文件 | 说明 |
|------|------|
| settings.py | 主配置文件（Pydantic Settings） |
| logging.yaml | 日志配置 |
| prompts.yaml | Agent提示词配置 |

## 环境变量

在项目根目录的 `.env` 文件中配置：

```env
# 数据库
DATABASE_URL=mysql+pymysql://root:password@localhost:3306/reqtestautoagent

# Redis
REDIS_URL=redis://localhost:6379/0

# LLM
LLM_API_KEY=your-api-key
LLM_MODEL=gpt-3.5-turbo

# 应用
DEBUG=True
SECRET_KEY=your-secret-key
```

## 使用示例

```python
from config.settings import get_settings

settings = get_settings()
print(settings.DATABASE_URL)
```
