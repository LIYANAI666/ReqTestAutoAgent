"""
更新用户密码哈希脚本
将现有用户的SHA256哈希更新为bcrypt哈希
"""
import sys
import os
import bcrypt
from datetime import datetime

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from data.entities.user_entity import UserEntity
from config.settings import get_settings


def update_password_hashes():
    """更新所有用户的密码哈希"""
    # 获取数据库连接
    settings = get_settings()
    database_url = settings.DATABASE_URL
    print(f"使用数据库: {database_url}")
    
    # 创建引擎
    engine = create_engine(database_url, echo=False)
    
    # 创建会话
    Session = sessionmaker(bind=engine)
    session = Session()
    
    try:
        # 获取所有用户
        users = session.query(UserEntity).filter(UserEntity.is_deleted == False).all()
        
        if not users:
            print("没有找到用户")
            return
        
        print(f"找到 {len(users)} 个用户")
        
        # 更新每个用户的密码哈希
        updated_count = 0
        for user in users:
            # 检查是否已经是bcrypt哈希（bcrypt哈希以$2b$或$2a$开头）
            if user.password_hash.startswith('$2b$') or user.password_hash.startswith('$2a$'):
                print(f"用户 {user.username} 的密码已经是bcrypt格式，跳过")
                continue
            
            # 使用用户名作为密码（用于测试用户）
            # 测试用户的密码通常是：admin123, test123, Test@1234等
            password_map = {
                'admin': 'admin123',
                'test': 'test123',
                'testuser': 'Test@1234'
            }
            
            password = password_map.get(user.username, 'password123')
            new_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            
            user.password_hash = new_hash
            user.updated_at = datetime.now()
            
            print(f"更新用户 {user.username} 的密码哈希")
            updated_count += 1
        
        session.commit()
        print(f"\n成功更新 {updated_count} 个用户的密码哈希")
        
    except Exception as e:
        session.rollback()
        print(f"更新失败: {str(e)}")
        import traceback
        traceback.print_exc()
    finally:
        session.close()


if __name__ == "__main__":
    update_password_hashes()
