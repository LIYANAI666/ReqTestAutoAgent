"""
日志工具函数
基于loguru的日志管理模块
"""
import logging
import yaml
import os
from typing import Optional
from loguru import logger as loguru_logger

from config.settings import settings


def setup_logging(config_path: str = "config/logging.yaml") -> None:
    """
    配置日志系统
    
    Args:
        config_path: 日志配置文件路径
    """
    # 移除默认处理器
    loguru_logger.remove()
    
    # 创建logs目录
    os.makedirs("logs", exist_ok=True)
    
    # 获取配置
    log_level = settings.LOG_LEVEL
    log_file = settings.LOG_FILE
    log_max_size = settings.LOG_MAX_SIZE
    log_backup_count = settings.LOG_BACKUP_COUNT
    
    # 添加控制台处理器
    loguru_logger.add(
        sink=lambda msg: print(msg, end=""),
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name} | {message}",
        level=log_level,
        filter=lambda record: record["level"].name != "ERROR"
    )
    
    # 添加文件处理器（所有日志）
    loguru_logger.add(
        sink=log_file,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
        level="DEBUG",
        rotation="10 MB",
        retention=log_backup_count,
        compression="zip",
        encoding="utf-8"
    )
    
    # 添加错误日志文件处理器
    error_log_file = log_file.replace(".log", "_error.log")
    loguru_logger.add(
        sink=error_log_file,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
        level="ERROR",
        rotation="10 MB",
        retention=log_backup_count,
        compression="zip",
        encoding="utf-8"
    )


def get_logger(name: Optional[str] = None) -> loguru_logger.__class__:
    """
    获取日志记录器
    
    Args:
        name: 日志记录器名称，通常为模块名或类名
    
    Returns:
        日志记录器实例
    """
    if name:
        return loguru_logger.bind(module=name)
    return loguru_logger


def log_debug(message: str, **kwargs) -> None:
    """
    记录调试级别日志
    
    Args:
        message: 日志消息
        **kwargs: 额外的上下文信息
    """
    loguru_logger.debug(message, **kwargs)


def log_info(message: str, **kwargs) -> None:
    """
    记录信息级别日志
    
    Args:
        message: 日志消息
        **kwargs: 额外的上下文信息
    """
    loguru_logger.info(message, **kwargs)


def log_warning(message: str, **kwargs) -> None:
    """
    记录警告级别日志
    
    Args:
        message: 日志消息
        **kwargs: 额外的上下文信息
    """
    loguru_logger.warning(message, **kwargs)


def log_error(message: str, exc_info: bool = False, **kwargs) -> None:
    """
    记录错误级别日志
    
    Args:
        message: 日志消息
        exc_info: 是否包含异常信息
        **kwargs: 额外的上下文信息
    """
    if exc_info:
        loguru_logger.exception(message, **kwargs)
    else:
        loguru_logger.error(message, **kwargs)


def log_critical(message: str, exc_info: bool = False, **kwargs) -> None:
    """
    记录严重错误级别日志
    
    Args:
        message: 日志消息
        exc_info: 是否包含异常信息
        **kwargs: 额外的上下文信息
    """
    if exc_info:
        loguru_logger.exception(message, **kwargs)
    else:
        loguru_logger.critical(message, **kwargs)


# 初始化日志配置
setup_logging()