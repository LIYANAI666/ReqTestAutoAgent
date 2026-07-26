"""
数据库初始化脚本
创建用户认证相关的数据库表
"""
import sys
import os

# 添加项目路径到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.database import get_database, Base
from data.entities.user_entity import UserEntity, LoginLogEntity
from utils.logger import get_logger

logger = get_logger(__name__)


def init_database():
    """
    初始化数据库表
    """
    try:
        # 获取数据库实例
        db = get_database()
        
        # 创建所有表
        db.create_all()
        
        logger.info("数据库表创建成功！")
        print("[SUCCESS] 数据库表创建成功！")
        
        # 打印已创建的表
        print("\n[INFO] 已创建的表：")
        for table in Base.metadata.tables.keys():
            print(f"  - {table}")
            
    except Exception as e:
        logger.error(f"数据库初始化失败: {str(e)}")
        print(f"[ERROR] 数据库初始化失败: {str(e)}")
        raise


def show_table_structure():
    """
    显示用户表结构
    """
    print("\n📊 用户表结构 (users):")
    print("-" * 60)
    print(f"{'字段名':<20} {'类型':<15} {'约束':<20}")
    print("-" * 60)
    
    # 用户表字段定义
    user_fields = [
        ("id", "INT", "主键, 自增"),
        ("user_id", "VARCHAR(50)", "唯一, 索引, 非空"),
        ("username", "VARCHAR(32)", "唯一, 索引, 非空"),
        ("email", "VARCHAR(255)", "唯一, 索引"),
        ("phone", "VARCHAR(20)", "索引"),
        ("password_hash", "VARCHAR(255)", "非空"),
        ("nickname", "VARCHAR(100)", "可选"),
        ("real_name", "VARCHAR(100)", "可选"),
        ("department", "VARCHAR(100)", "可选"),
        ("role", "VARCHAR(50)", "默认: user"),
        ("is_active", "BOOLEAN", "默认: True"),
        ("is_locked", "BOOLEAN", "默认: False"),
        ("failed_login_attempts", "INT", "默认: 0"),
        ("lock_time", "DATETIME", "可选"),
        ("last_login_at", "DATETIME", "可选"),
        ("last_login_ip", "VARCHAR(50)", "可选"),
        ("is_deleted", "BOOLEAN", "默认: False"),
        ("deleted_at", "DATETIME", "可选"),
        ("created_at", "DATETIME", "默认: 当前时间"),
        ("updated_at", "DATETIME", "默认: 当前时间, 更新时自动更新"),
    ]
    
    for field in user_fields:
        print(f"{field[0]:<20} {field[1]:<15} {field[2]:<20}")
    
    print("\n📊 登录日志表结构 (login_logs):")
    print("-" * 60)
    print(f"{'字段名':<20} {'类型':<15} {'约束':<20}")
    print("-" * 60)
    
    log_fields = [
        ("id", "INT", "主键, 自增"),
        ("user_id", "VARCHAR(50)", "非空"),
        ("username", "VARCHAR(100)", "非空"),
        ("ip_address", "VARCHAR(50)", "可选"),
        ("user_agent", "VARCHAR(500)", "可选"),
        ("status", "VARCHAR(20)", "非空"),
        ("error_message", "VARCHAR(500)", "可选"),
        ("login_at", "DATETIME", "默认: 当前时间"),
    ]
    
    for field in log_fields:
        print(f"{field[0]:<20} {field[1]:<15} {field[2]:<20}")


if __name__ == "__main__":
    print("[INFO] 开始初始化数据库...")
    print("=" * 60)
    
    init_database()
    show_table_structure()
    
    print("\n[INFO] 数据库初始化完成！")
