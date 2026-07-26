"""
Word文档解析器
使用python-docx解析Word文件内容
"""
import os
from typing import Optional, List, Dict, Any
from docx import Document
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from docx.shared import Pt

from ..logger import get_logger

logger = get_logger(__name__)


class WordParser:
    """
    Word文档解析器类
    
    提供Word文件的解析功能，提取文本内容、标题结构和元数据
    """
    
    def __init__(self):
        pass
    
    def parse(self, file_path: str) -> Dict[str, Any]:
        """
        解析Word文件
        
        Args:
            file_path: Word文件路径
        
        Returns:
            解析结果字典，包含content、metadata、sections等字段
        """
        result = {
            "content": "",
            "metadata": {},
            "sections": [],
            "paragraphs": [],
            "tables": [],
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
            
            # 打开Word文件
            doc = Document(file_path)
            
            # 获取元数据
            result["metadata"] = self._extract_metadata(doc)
            
            # 提取段落内容
            full_content = []
            current_section = {
                "title": None,
                "level": 0,
                "content": []
            }
            
            for paragraph in doc.paragraphs:
                paragraph_info = self._parse_paragraph(paragraph)
                result["paragraphs"].append(paragraph_info)
                
                text = paragraph_info["text"]
                if not text.strip():
                    continue
                
                full_content.append(text)
                
                # 处理标题结构
                if paragraph_info["is_heading"]:
                    # 保存上一个section
                    if current_section["title"]:
                        result["sections"].append(current_section)
                    
                    # 开始新的section
                    current_section = {
                        "title": text,
                        "level": paragraph_info["heading_level"],
                        "content": []
                    }
                elif current_section["title"]:
                    current_section["content"].append(text)
            
            # 添加最后一个section
            if current_section["title"]:
                result["sections"].append(current_section)
            
            # 提取表格内容
            result["tables"] = self._extract_tables(doc)
            
            # 合并所有内容
            result["content"] = "\n\n".join(full_content)
            
            logger.info(f"Word解析完成: {file_path}, 段落数: {len(result['paragraphs'])}, "
                        f"章节数: {len(result['sections'])}, 表格数: {len(result['tables'])}")
        
        except Exception as e:
            result["success"] = False
            result["error"] = f"解析Word文件失败: {str(e)}"
            logger.error(result["error"])
        
        return result
    
    def _extract_metadata(self, doc: Document) -> Dict[str, Any]:
        """
        提取Word文档元数据
        
        Args:
            doc: Document实例
        
        Returns:
            元数据字典
        """
        metadata = {}
        
        try:
            core_props = doc.core_properties
            metadata["title"] = core_props.title or ""
            metadata["author"] = core_props.author or ""
            metadata["subject"] = core_props.subject or ""
            metadata["keywords"] = core_props.keywords or ""
            metadata["comments"] = core_props.comments or ""
            metadata["last_modified_by"] = core_props.last_modified_by or ""
            metadata["created"] = core_props.created
            metadata["modified"] = core_props.modified
            metadata["revision"] = core_props.revision or ""
        except Exception as e:
            logger.warning(f"提取Word元数据失败: {str(e)}")
        
        return metadata
    
    def _parse_paragraph(self, paragraph) -> Dict[str, Any]:
        """
        解析单个段落
        
        Args:
            paragraph: 段落对象
        
        Returns:
            段落信息字典
        """
        result = {
            "text": "",
            "style": "",
            "is_heading": False,
            "heading_level": 0,
            "alignment": "",
            "font_size": None,
            "bold": False,
            "italic": False,
            "underline": False
        }
        
        try:
            result["text"] = paragraph.text
            
            # 段落样式
            if paragraph.style:
                result["style"] = paragraph.style.name
                
                # 判断是否为标题
                if paragraph.style.name.startswith("Heading"):
                    result["is_heading"] = True
                    try:
                        result["heading_level"] = int(paragraph.style.name.replace("Heading ", ""))
                    except ValueError:
                        result["heading_level"] = 0
            
            # 对齐方式
            if paragraph.alignment:
                alignment_map = {
                    WD_PARAGRAPH_ALIGNMENT.LEFT: "left",
                    WD_PARAGRAPH_ALIGNMENT.CENTER: "center",
                    WD_PARAGRAPH_ALIGNMENT.RIGHT: "right",
                    WD_PARAGRAPH_ALIGNMENT.JUSTIFY: "justify"
                }
                result["alignment"] = alignment_map.get(paragraph.alignment, str(paragraph.alignment))
            
            # 字体属性（取第一个run的属性）
            if paragraph.runs:
                run = paragraph.runs[0]
                result["bold"] = run.bold or False
                result["italic"] = run.italic or False
                result["underline"] = run.underline or False
                if run.font.size:
                    result["font_size"] = run.font.size.pt
        
        except Exception as e:
            logger.warning(f"解析段落失败: {str(e)}")
        
        return result
    
    def _extract_tables(self, doc: Document) -> List[Dict[str, Any]]:
        """
        提取Word文档中的表格
        
        Args:
            doc: Document实例
        
        Returns:
            表格列表
        """
        tables = []
        
        for table_idx, table in enumerate(doc.tables):
            table_data = {
                "table_index": table_idx + 1,
                "rows": [],
                "row_count": len(table.rows),
                "col_count": len(table.columns) if table.columns else 0
            }
            
            for row in table.rows:
                row_data = []
                for cell in row.cells:
                    row_data.append(cell.text.strip())
                table_data["rows"].append(row_data)
            
            tables.append(table_data)
        
        return tables
    
    def extract_text(self, file_path: str) -> str:
        """
        仅提取Word文件的文本内容
        
        Args:
            file_path: Word文件路径
        
        Returns:
            提取的文本内容
        """
        result = self.parse(file_path)
        return result["content"] if result["success"] else ""
    
    def extract_sections(self, file_path: str) -> List[Dict[str, Any]]:
        """
        提取Word文件的章节结构
        
        Args:
            file_path: Word文件路径
        
        Returns:
            章节列表
        """
        result = self.parse(file_path)
        return result["sections"] if result["success"] else []
    
    def extract_tables(self, file_path: str) -> List[Dict[str, Any]]:
        """
        提取Word文件中的表格
        
        Args:
            file_path: Word文件路径
        
        Returns:
            表格列表
        """
        result = self.parse(file_path)
        return result["tables"] if result["success"] else []