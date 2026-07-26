"""
文档解析器模块
提供PDF、Word、Markdown等文档的解析功能
"""

from .pdf_parser import PDFParser
from .word_parser import WordParser
from .markdown_parser import MarkdownParser


class DocumentParser:
    """
    文档解析器工厂类
    
    根据文件类型自动选择合适的解析器
    """
    
    def __init__(self):
        self.parsers = {
            "pdf": PDFParser(),
            "docx": WordParser(),
            "md": MarkdownParser(),
            "txt": MarkdownParser()  # TXT文件也用Markdown解析器处理
        }
    
    def get_parser(self, file_type: str):
        """
        获取指定类型的解析器
        
        Args:
            file_type: 文件类型（pdf, docx, md, txt）
        
        Returns:
            对应的解析器实例，如果不支持则返回None
        """
        return self.parsers.get(file_type.lower())
    
    def parse(self, file_path: str, file_type: str = None):
        """
        解析文档文件
        
        Args:
            file_path: 文件路径
            file_type: 文件类型（可选，自动从文件扩展名推断）
        
        Returns:
            解析结果字典
        """
        if file_type is None:
            # 从文件扩展名推断类型
            import os
            file_ext = os.path.splitext(file_path)[1][1:].lower()
            file_type = file_ext
        
        parser = self.get_parser(file_type)
        if parser:
            return parser.parse(file_path)
        else:
            return {
                "success": False,
                "error": f"不支持的文件类型: {file_type}"
            }
    
    def extract_text(self, file_path: str, file_type: str = None) -> str:
        """
        提取文档的文本内容
        
        Args:
            file_path: 文件路径
            file_type: 文件类型（可选）
        
        Returns:
            提取的文本内容
        """
        result = self.parse(file_path, file_type)
        return result.get("content", "") if result.get("success") else ""


# 创建全局文档解析器实例
document_parser = DocumentParser()


__all__ = [
    "PDFParser",
    "WordParser",
    "MarkdownParser",
    "DocumentParser",
    "document_parser"
]