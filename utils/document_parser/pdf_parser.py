"""
PDF文档解析器
使用PyPDF2解析PDF文件内容
"""
import os
from typing import Optional, List, Dict, Any
from PyPDF2 import PdfReader

from ..logger import get_logger

logger = get_logger(__name__)


class PDFParser:
    """
    PDF文档解析器类
    
    提供PDF文件的解析功能，提取文本内容和元数据
    """
    
    def __init__(self):
        pass
    
    def parse(self, file_path: str) -> Dict[str, Any]:
        """
        解析PDF文件
        
        Args:
            file_path: PDF文件路径
        
        Returns:
            解析结果字典，包含content、metadata、pages等字段
        """
        result = {
            "content": "",
            "metadata": {},
            "pages": [],
            "page_count": 0,
            "success": True,
            "error": None
        }
        
        try:
            # 检查文件是否存在
            if not os.path.exists(file_path):
                result["success"] = False
                result["error"] = f"文件不存在: {file_path}"
                logger.error(result["error"])
                return result
            
            # 打开PDF文件
            with open(file_path, "rb") as f:
                reader = PdfReader(f)
                
                # 获取元数据
                result["metadata"] = self._extract_metadata(reader)
                result["page_count"] = len(reader.pages)
                
                # 提取每页内容
                full_content = []
                for page_num, page in enumerate(reader.pages, 1):
                    try:
                        page_content = page.extract_text()
                        if page_content:
                            full_content.append(page_content)
                            result["pages"].append({
                                "page_number": page_num,
                                "content": page_content,
                                "word_count": len(page_content.split()),
                                "char_count": len(page_content)
                            })
                        else:
                            result["pages"].append({
                                "page_number": page_num,
                                "content": "",
                                "word_count": 0,
                                "char_count": 0,
                                "warning": "该页无法提取文本（可能是扫描件）"
                            })
                            logger.warning(f"PDF第{page_num}页无法提取文本")
                    except Exception as e:
                        result["pages"].append({
                            "page_number": page_num,
                            "content": "",
                            "word_count": 0,
                            "char_count": 0,
                            "error": str(e)
                        })
                        logger.error(f"解析PDF第{page_num}页失败: {str(e)}")
                
                # 合并所有页面内容
                result["content"] = "\n\n".join(full_content)
                
                logger.info(f"PDF解析完成: {file_path}, 页数: {result['page_count']}, 总字符数: {len(result['content'])}")
        
        except Exception as e:
            result["success"] = False
            result["error"] = f"解析PDF文件失败: {str(e)}"
            logger.error(result["error"])
        
        return result
    
    def _extract_metadata(self, reader: PdfReader) -> Dict[str, Any]:
        """
        提取PDF元数据
        
        Args:
            reader: PdfReader实例
        
        Returns:
            元数据字典
        """
        metadata = {}
        
        try:
            info = reader.metadata
            if info:
                metadata["title"] = info.get("/Title", "").strip()
                metadata["author"] = info.get("/Author", "").strip()
                metadata["subject"] = info.get("/Subject", "").strip()
                metadata["creator"] = info.get("/Creator", "").strip()
                metadata["producer"] = info.get("/Producer", "").strip()
                metadata["creation_date"] = info.get("/CreationDate", "").strip()
                metadata["modification_date"] = info.get("/ModDate", "").strip()
        except Exception as e:
            logger.warning(f"提取PDF元数据失败: {str(e)}")
        
        return metadata
    
    def extract_text(self, file_path: str) -> str:
        """
        仅提取PDF文件的文本内容
        
        Args:
            file_path: PDF文件路径
        
        Returns:
            提取的文本内容
        """
        result = self.parse(file_path)
        return result["content"] if result["success"] else ""
    
    def extract_pages(self, file_path: str) -> List[Dict[str, Any]]:
        """
        提取PDF文件的每页内容
        
        Args:
            file_path: PDF文件路径
        
        Returns:
            每页内容列表
        """
        result = self.parse(file_path)
        return result["pages"] if result["success"] else []
    
    def get_page_count(self, file_path: str) -> int:
        """
        获取PDF页数
        
        Args:
            file_path: PDF文件路径
        
        Returns:
            页数，失败返回0
        """
        try:
            with open(file_path, "rb") as f:
                reader = PdfReader(f)
                return len(reader.pages)
        except Exception as e:
            logger.error(f"获取PDF页数失败: {str(e)}")
            return 0
    
    def is_scanned_pdf(self, file_path: str, threshold: int = 100) -> bool:
        """
        判断PDF是否为扫描件（图片形式）
        
        Args:
            file_path: PDF文件路径
            threshold: 判断阈值（字符数）
        
        Returns:
            是否为扫描件
        """
        content = self.extract_text(file_path)
        # 如果提取的字符数少于阈值，可能是扫描件
        return len(content) < threshold