from typing import Optional
from datetime import datetime

class YinXiangNotebook:
    def __init__(self):
        self.server_name = "mcp_Yin_Xiang_Bi_Ji_MCP"
        self.tool_name = "save-note"
    
    def _generate_title(self, category: str, title: Optional[str] = None) -> str:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if title:
            return f"{category} - {title} - {timestamp}"
        return f"{category} - 记录 - {timestamp}"
    
    def _format_content(self, content: str, category: str, tags: Optional[list] = None) -> str:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        lines = []
        lines.append(f"分类: {category}")
        lines.append(f"时间: {timestamp}")
        if tags:
            lines.append(f"标签: {', '.join(tags)}")
        lines.append("")
        lines.append(content)
        return "\n".join(lines)
    
    def save_note(self, title: str, content: str, category: str = "其他", tags: Optional[list] = None):
        formatted_title = self._generate_title(category, title)
        formatted_content = self._format_content(content, category, tags)
        
        from mcp import run_mcp
        result = run_mcp(
            server_name=self.server_name,
            tool_name=self.tool_name,
            args={
                "title": formatted_title,
                "content": formatted_content
            }
        )
        return result
    
    def record_step(self, step: str, details: str = "", tags: Optional[list] = None):
        content = f"步骤: {step}\n\n详情: {details}"
        return self.save_note(step, content, "关键步骤", tags)
    
    def record_pitfall(self, problem: str, solution: str = "", tags: Optional[list] = None):
        content = f"问题: {problem}\n\n解决方案: {solution}"
        return self.save_note(problem, content, "踩坑点", tags)
    
    def record_code(self, code: str, language: str = "python", description: str = "", tags: Optional[list] = None):
        content = f"描述: {description}\n\n语言: {language}\n\n代码:\n{code}"
        return self.save_note(f"代码片段", content, "代码片段", tags)
    
    def record_test_result(self, test_name: str, result: str, details: str = "", tags: Optional[list] = None):
        status = "通过" if result.lower() in ["pass", "passed", "通过", "成功"] else "失败"
        content = f"测试名称: {test_name}\n\n状态: {status}\n\n详情: {details}"
        return self.save_note(test_name, content, "测试结果", tags)