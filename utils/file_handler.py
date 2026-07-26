"""
文件处理工具
提供文件上传、验证、存储等功能
"""
import os
import hashlib
import uuid
from typing import Optional, List, Dict, Any
from datetime import datetime

from config.settings import settings
from .logger import get_logger

logger = get_logger(__name__)


class FileHandler:
    """
    文件处理器类
    
    提供文件上传、验证、存储、读取等功能
    """
    
    def __init__(self):
        self.allowed_file_types = settings.ALLOWED_FILE_TYPES
        self.max_file_size = settings.MAX_FILE_SIZE
    
    def validate_file(self, file_path: str) -> Dict[str, Any]:
        """
        验证文件是否符合要求
        
        Args:
            file_path: 文件路径
        
        Returns:
            验证结果字典，包含valid、message、file_info等字段
        """
        result = {
            "valid": True,
            "message": "文件验证通过",
            "file_info": {}
        }
        
        # 检查文件是否存在
        if not os.path.exists(file_path):
            result["valid"] = False
            result["message"] = "文件不存在"
            logger.error(f"文件不存在: {file_path}")
            return result
        
        # 检查文件大小
        file_size = os.path.getsize(file_path)
        if file_size > self.max_file_size:
            result["valid"] = False
            result["message"] = f"文件大小超过限制（最大{self.max_file_size/1024/1024:.1f}MB）"
            logger.error(f"文件大小超限: {file_path}, 大小: {file_size/1024/1024:.1f}MB")
            return result
        
        # 检查文件类型
        file_ext = self.get_file_extension(file_path).lower()
        if file_ext not in self.allowed_file_types:
            result["valid"] = False
            result["message"] = f"不支持的文件类型: {file_ext}，支持的类型: {', '.join(self.allowed_file_types)}"
            logger.error(f"不支持的文件类型: {file_path}, 类型: {file_ext}")
            return result
        
        # 获取文件信息
        result["file_info"] = {
            "file_name": os.path.basename(file_path),
            "file_extension": file_ext,
            "file_size": file_size,
            "file_size_human": self.format_file_size(file_size),
            "file_hash": self.calculate_file_hash(file_path),
            "created_at": datetime.fromtimestamp(os.path.getctime(file_path)),
            "modified_at": datetime.fromtimestamp(os.path.getmtime(file_path))
        }
        
        logger.info(f"文件验证通过: {file_path}")
        return result
    
    def get_file_extension(self, file_path: str) -> str:
        """
        获取文件扩展名
        
        Args:
            file_path: 文件路径
        
        Returns:
            文件扩展名（不含点）
        """
        return os.path.splitext(file_path)[1][1:].lower()
    
    def calculate_file_hash(self, file_path: str, hash_algorithm: str = "sha256") -> str:
        """
        计算文件哈希值
        
        Args:
            file_path: 文件路径
            hash_algorithm: 哈希算法，默认为sha256
        
        Returns:
            文件哈希值
        """
        hash_obj = hashlib.new(hash_algorithm)
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                hash_obj.update(chunk)
        return hash_obj.hexdigest()
    
    def format_file_size(self, size_bytes: int) -> str:
        """
        格式化文件大小为人类可读格式
        
        Args:
            size_bytes: 文件大小（字节）
        
        Returns:
            格式化后的文件大小字符串
        """
        if size_bytes == 0:
            return "0 B"
        
        size_names = ["B", "KB", "MB", "GB", "TB"]
        i = 0
        while size_bytes >= 1024 and i < len(size_names) - 1:
            size_bytes /= 1024
            i += 1
        
        return f"{size_bytes:.1f} {size_names[i]}"
    
    def generate_unique_filename(self, original_filename: str) -> str:
        """
        生成唯一文件名
        
        Args:
            original_filename: 原始文件名
        
        Returns:
            唯一文件名
        """
        file_ext = self.get_file_extension(original_filename)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_id = str(uuid.uuid4())[:8]
        return f"{timestamp}_{unique_id}.{file_ext}"
    
    def save_file(self, file_content: bytes, original_filename: str, target_dir: str) -> str:
        """
        保存文件到指定目录
        
        Args:
            file_content: 文件内容（字节）
            original_filename: 原始文件名
            target_dir: 目标目录
        
        Returns:
            保存后的文件路径
        """
        # 创建目标目录
        os.makedirs(target_dir, exist_ok=True)
        
        # 生成唯一文件名
        unique_filename = self.generate_unique_filename(original_filename)
        target_path = os.path.join(target_dir, unique_filename)
        
        # 保存文件
        with open(target_path, "wb") as f:
            f.write(file_content)
        
        logger.info(f"文件保存成功: {target_path}")
        return target_path
    
    def read_file(self, file_path: str, encoding: str = "utf-8") -> str:
        """
        读取文件内容
        
        Args:
            file_path: 文件路径
            encoding: 文件编码，默认为utf-8
        
        Returns:
            文件内容
        """
        with open(file_path, "r", encoding=encoding, errors="ignore") as f:
            return f.read()
    
    def write_file(self, file_path: str, content: str, encoding: str = "utf-8") -> None:
        """
        写入文件内容
        
        Args:
            file_path: 文件路径
            content: 文件内容
            encoding: 文件编码，默认为utf-8
        """
        # 创建父目录
        parent_dir = os.path.dirname(file_path)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        
        with open(file_path, "w", encoding=encoding) as f:
            f.write(content)
        
        logger.info(f"文件写入成功: {file_path}")
    
    def delete_file(self, file_path: str) -> bool:
        """
        删除文件
        
        Args:
            file_path: 文件路径
        
        Returns:
            是否删除成功
        """
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                logger.info(f"文件删除成功: {file_path}")
                return True
            else:
                logger.warning(f"文件不存在，无需删除: {file_path}")
                return True
        except Exception as e:
            logger.error(f"文件删除失败: {file_path}, 错误: {str(e)}")
            return False
    
    def list_files(self, directory: str, extensions: Optional[List[str]] = None) -> List[str]:
        """
        列出目录中的文件
        
        Args:
            directory: 目录路径
            extensions: 文件扩展名过滤列表
        
        Returns:
            文件路径列表
        """
        files = []
        for item in os.listdir(directory):
            item_path = os.path.join(directory, item)
            if os.path.isfile(item_path):
                if extensions:
                    file_ext = self.get_file_extension(item_path)
                    if file_ext in extensions:
                        files.append(item_path)
                else:
                    files.append(item_path)
        
        # 按修改时间排序（最新的在前）
        files.sort(key=lambda x: os.path.getmtime(x), reverse=True)
        
        return files
    
    def get_file_metadata(self, file_path: str) -> Dict[str, Any]:
        """
        获取文件元数据
        
        Args:
            file_path: 文件路径
        
        Returns:
            文件元数据字典
        """
        if not os.path.exists(file_path):
            return {}
        
        stat = os.stat(file_path)
        return {
            "file_name": os.path.basename(file_path),
            "file_path": file_path,
            "file_size": stat.st_size,
            "file_size_human": self.format_file_size(stat.st_size),
            "created_at": datetime.fromtimestamp(stat.st_ctime),
            "modified_at": datetime.fromtimestamp(stat.st_mtime),
            "accessed_at": datetime.fromtimestamp(stat.st_atime),
            "file_hash": self.calculate_file_hash(file_path)
        }


# 创建全局文件处理器实例
file_handler = FileHandler()