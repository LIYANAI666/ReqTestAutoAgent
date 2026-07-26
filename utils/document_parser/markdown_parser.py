"""
Markdown文档解析器
解析Markdown文件内容，提取结构化信息
"""
import os
import re
from typing import Optional, List, Dict, Any

from ..logger import get_logger

logger = get_logger(__name__)


class MarkdownParser:
    """
    Markdown文档解析器类
    
    提供Markdown文件的解析功能，提取文本内容、标题结构、代码块等
    """
    
    def __init__(self):
        # 正则表达式模式
        self.heading_pattern = re.compile(r'^(#{1,6})\s+(.+)')
        self.code_block_pattern = re.compile(r'```(\w+)?\n([\s\S]*?)```')
        self.link_pattern = re.compile(r'\[([^\]]+)\]\(([^)]+)\)')
        self.image_pattern = re.compile(r'!\[([^\]]*)\]\(([^)]+)\)')
        self.bold_pattern = re.compile(r'\*\*([^*]+)\*\*')
        self.italic_pattern = re.compile(r'\*([^*]+)\*')
        self.list_pattern = re.compile(r'^(\s*)([-*+]|\d+\.)\s+(.+)')
        self.table_pattern = re.compile(r'^\|.*\|$')
    
    def parse(self, file_path: str) -> Dict[str, Any]:
        """
        解析Markdown文件
        
        Args:
            file_path: Markdown文件路径
        
        Returns:
            解析结果字典，包含content、metadata、sections、code_blocks等字段
        """
        result = {
            "content": "",
            "metadata": {},
            "sections": [],
            "paragraphs": [],
            "code_blocks": [],
            "links": [],
            "images": [],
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
            
            # 读取文件内容
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            
            result["content"] = content
            
            # 提取元数据（从文件头）
            result["metadata"] = self._extract_metadata(content)
            
            # 提取章节结构
            result["sections"] = self._extract_sections(content)
            
            # 提取段落
            result["paragraphs"] = self._extract_paragraphs(content)
            
            # 提取代码块
            result["code_blocks"] = self._extract_code_blocks(content)
            
            # 提取链接
            result["links"] = self._extract_links(content)
            
            # 提取图片
            result["images"] = self._extract_images(content)
            
            # 提取表格
            result["tables"] = self._extract_tables(content)
            
            logger.info(f"Markdown解析完成: {file_path}, 章节数: {len(result['sections'])}, "
                        f"代码块数: {len(result['code_blocks'])}, 链接数: {len(result['links'])}")
        
        except Exception as e:
            result["success"] = False
            result["error"] = f"解析Markdown文件失败: {str(e)}"
            logger.error(result["error"])
        
        return result
    
    def _extract_metadata(self, content: str) -> Dict[str, Any]:
        """
        提取Markdown文件头元数据（YAML front matter）
        
        Args:
            content: Markdown内容
        
        Returns:
            元数据字典
        """
        metadata = {}
        
        # 检查是否有YAML front matter
        if content.startswith("---"):
            end_marker = content.find("\n---\n")
            if end_marker != -1:
                yaml_content = content[4:end_marker]
                try:
                    import yaml
                    metadata = yaml.safe_load(yaml_content)
                except Exception as e:
                    logger.warning(f"解析YAML front matter失败: {str(e)}")
        
        return metadata
    
    def _extract_sections(self, content: str) -> List[Dict[str, Any]]:
        """
        提取Markdown的章节结构
        
        Args:
            content: Markdown内容
        
        Returns:
            章节列表
        """
        sections = []
        lines = content.split("\n")
        current_section = {
            "title": None,
            "level": 0,
            "content": [],
            "start_line": 0,
            "end_line": 0
        }
        
        for line_num, line in enumerate(lines, 1):
            match = self.heading_pattern.match(line)
            if match:
                # 保存上一个section
                if current_section["title"]:
                    current_section["end_line"] = line_num - 1
                    sections.append(current_section)
                
                # 开始新的section
                current_section = {
                    "title": match.group(2).strip(),
                    "level": len(match.group(1)),
                    "content": [],
                    "start_line": line_num,
                    "end_line": 0
                }
            elif current_section["title"]:
                current_section["content"].append(line)
        
        # 添加最后一个section
        if current_section["title"]:
            current_section["end_line"] = len(lines)
            sections.append(current_section)
        
        return sections
    
    def _extract_paragraphs(self, content: str) -> List[Dict[str, Any]]:
        """
        提取Markdown的段落内容
        
        Args:
            content: Markdown内容
        
        Returns:
            段落列表
        """
        paragraphs = []
        lines = content.split("\n")
        current_paragraph = {
            "content": "",
            "start_line": 0,
            "is_heading": False,
            "heading_level": 0,
            "is_code_block": False,
            "is_list": False,
            "is_table": False
        }
        
        in_code_block = False
        
        for line_num, line in enumerate(lines, 1):
            # 检查代码块边界
            if line.startswith("```"):
                in_code_block = not in_code_block
                if current_paragraph["content"]:
                    paragraphs.append(current_paragraph)
                current_paragraph = {
                    "content": line,
                    "start_line": line_num,
                    "is_heading": False,
                    "heading_level": 0,
                    "is_code_block": True,
                    "is_list": False,
                    "is_table": False
                }
                continue
            
            # 空行分隔段落
            if not line.strip() and not in_code_block:
                if current_paragraph["content"]:
                    paragraphs.append(current_paragraph)
                current_paragraph = {
                    "content": "",
                    "start_line": line_num,
                    "is_heading": False,
                    "heading_level": 0,
                    "is_code_block": False,
                    "is_list": False,
                    "is_table": False
                }
                continue
            
            # 检查标题
            heading_match = self.heading_pattern.match(line)
            if heading_match:
                if current_paragraph["content"]:
                    paragraphs.append(current_paragraph)
                current_paragraph = {
                    "content": line,
                    "start_line": line_num,
                    "is_heading": True,
                    "heading_level": len(heading_match.group(1)),
                    "is_code_block": False,
                    "is_list": False,
                    "is_table": False
                }
                continue
            
            # 检查列表
            list_match = self.list_pattern.match(line)
            if list_match:
                if current_paragraph["content"] and not current_paragraph["is_list"]:
                    paragraphs.append(current_paragraph)
                current_paragraph = {
                    "content": line,
                    "start_line": line_num,
                    "is_heading": False,
                    "heading_level": 0,
                    "is_code_block": False,
                    "is_list": True,
                    "is_table": False
                }
                continue
            
            # 检查表格
            if self.table_pattern.match(line):
                if current_paragraph["content"] and not current_paragraph["is_table"]:
                    paragraphs.append(current_paragraph)
                current_paragraph = {
                    "content": line,
                    "start_line": line_num,
                    "is_heading": False,
                    "heading_level": 0,
                    "is_code_block": False,
                    "is_list": False,
                    "is_table": True
                }
                continue
            
            # 普通段落
            if current_paragraph["content"]:
                current_paragraph["content"] += "\n" + line
            else:
                current_paragraph["content"] = line
                current_paragraph["start_line"] = line_num
        
        # 添加最后一个段落
        if current_paragraph["content"]:
            paragraphs.append(current_paragraph)
        
        return paragraphs
    
    def _extract_code_blocks(self, content: str) -> List[Dict[str, Any]]:
        """
        提取Markdown中的代码块
        
        Args:
            content: Markdown内容
        
        Returns:
            代码块列表
        """
        code_blocks = []
        
        for match in self.code_block_pattern.finditer(content):
            language = match.group(1) or "text"
            code = match.group(2)
            
            code_blocks.append({
                "language": language,
                "code": code.strip(),
                "start_pos": match.start(),
                "end_pos": match.end()
            })
        
        return code_blocks
    
    def _extract_links(self, content: str) -> List[Dict[str, Any]]:
        """
        提取Markdown中的链接
        
        Args:
            content: Markdown内容
        
        Returns:
            链接列表
        """
        links = []
        
        for match in self.link_pattern.finditer(content):
            text = match.group(1)
            url = match.group(2)
            
            links.append({
                "text": text,
                "url": url,
                "start_pos": match.start(),
                "end_pos": match.end()
            })
        
        return links
    
    def _extract_images(self, content: str) -> List[Dict[str, Any]]:
        """
        提取Markdown中的图片
        
        Args:
            content: Markdown内容
        
        Returns:
            图片列表
        """
        images = []
        
        for match in self.image_pattern.finditer(content):
            alt_text = match.group(1)
            url = match.group(2)
            
            images.append({
                "alt_text": alt_text,
                "url": url,
                "start_pos": match.start(),
                "end_pos": match.end()
            })
        
        return images
    
    def _extract_tables(self, content: str) -> List[Dict[str, Any]]:
        """
        提取Markdown中的表格
        
        Args:
            content: Markdown内容
        
        Returns:
            表格列表
        """
        tables = []
        lines = content.split("\n")
        current_table = None
        
        for line in lines:
            if self.table_pattern.match(line):
                if current_table is None:
                    current_table = {"rows": []}
                current_table["rows"].append([cell.strip() for cell in line.split("|")[1:-1]])
            elif current_table is not None:
                # 表格结束
                if len(current_table["rows"]) >= 2:  # 至少需要表头和分隔行
                    tables.append({
                        "headers": current_table["rows"][0],
                        "data": current_table["rows"][2:],
                        "row_count": len(current_table["rows"]),
                        "col_count": len(current_table["rows"][0]) if current_table["rows"] else 0
                    })
                current_table = None
        
        # 检查最后一个表格
        if current_table is not None and len(current_table["rows"]) >= 2:
            tables.append({
                "headers": current_table["rows"][0],
                "data": current_table["rows"][2:],
                "row_count": len(current_table["rows"]),
                "col_count": len(current_table["rows"][0]) if current_table["rows"] else 0
            })
        
        return tables
    
    def extract_text(self, file_path: str) -> str:
        """
        仅提取Markdown文件的文本内容（去除格式）
        
        Args:
            file_path: Markdown文件路径
        
        Returns:
            提取的文本内容
        """
        result = self.parse(file_path)
        if not result["success"]:
            return ""
        
        content = result["content"]
        
        # 移除代码块
        content = self.code_block_pattern.sub("", content)
        
        # 移除链接格式，保留文本
        content = self.link_pattern.sub(r"\1", content)
        
        # 移除图片格式
        content = self.image_pattern.sub("", content)
        
        # 移除标题格式
        content = self.heading_pattern.sub(r"\2", content)
        
        # 移除粗体和斜体格式
        content = self.bold_pattern.sub(r"\1", content)
        content = self.italic_pattern.sub(r"\1", content)
        
        # 移除表格分隔行
        content = re.sub(r'^\|[-|]+\|$', '', content, flags=re.MULTILINE)
        
        # 移除列表标记
        content = self.list_pattern.sub(r"\3", content)
        
        # 清理多余空白
        content = "\n".join([line.strip() for line in content.split("\n")])
        
        return content.strip()