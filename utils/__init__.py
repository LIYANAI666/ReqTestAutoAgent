"""
工具函数模块
提供日志、文件处理、文档解析等工具功能
"""

__version__ = "1.0.0"

# 日志工具
from .logger import (
    setup_logging,
    get_logger,
    log_debug,
    log_info,
    log_warning,
    log_error,
    log_critical
)

# 文件处理工具
from .file_handler import FileHandler, file_handler

# 文档解析器
from .document_parser import (
    PDFParser,
    WordParser,
    MarkdownParser,
    DocumentParser,
    document_parser
)

__all__ = [
    # 日志工具
    "setup_logging",
    "get_logger",
    "log_debug",
    "log_info",
    "log_warning",
    "log_error",
    "log_critical",
    
    # 文件处理工具
    "FileHandler",
    "file_handler",
    
    # 文档解析器
    "PDFParser",
    "WordParser",
    "MarkdownParser",
    "DocumentParser",
    "document_parser"
]