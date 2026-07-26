"""
初始化用户数据脚本
创建默认管理员和测试用户
完全独立，不依赖项目中其他模块
支持MySQL数据库
"""
import sys
import os
import bcrypt
from uuid import uuid4
from datetime import datetime

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 直接导入sqlalchemy，不导入项目中的database模块
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Boolean, Index
from sqlalchemy.orm import sessionmaker, declarative_base

# 创建独立的Base类
Base = declarative_base()


class UserEntity(Base):
    """用户实体"""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(50), unique=True, index=True, nullable=False)
    username = Column(String(100), unique=True, index=True, nullable=False)
    email = Column(String(255), unique=True, index=True)
    phone = Column(String(20), index=True)
    password_hash = Column(String(255), nullable=False)
    
    nickname = Column(String(100))
    real_name = Column(String(100))
    department = Column(String(100))
    role = Column(String(50), default="user")
    
    is_active = Column(Boolean, default=True)
    is_locked = Column(Boolean, default=False)
    failed_login_attempts = Column(Integer, default=0)
    lock_time = Column(DateTime)
    
    last_login_at = Column(DateTime)
    last_login_ip = Column(String(50))
    
    is_deleted = Column(Boolean, default=False)
    deleted_at = Column(DateTime)
    
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now)


class LoginLogEntity(Base):
    """登录日志实体"""
    __tablename__ = "login_logs"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(50), nullable=False)
    username = Column(String(100), nullable=False)
    ip_address = Column(String(50))
    user_agent = Column(String(500))
    status = Column(String(20), nullable=False)
    error_message = Column(String(500))
    login_at = Column(DateTime, default=datetime.now)


def hash_password(password: str) -> str:
    """密码哈希（使用bcrypt）"""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def init_default_users():
    """初始化默认用户"""
    # 从环境变量读取数据库配置
    database_url = os.getenv(
        "DATABASE_URL",
        "mysql+pymysql://root:123456@localhost:3306/reqtestautoagent"
    )
    
    print(f"使用数据库: {database_url}")
    
    # 创建引擎
    engine = create_engine(database_url, echo=False)
    
    # 创建表
    print("创建用户表...")
    UserEntity.__table__.create(bind=engine, checkfirst=True)
    LoginLogEntity.__table__.create(bind=engine, checkfirst=True)
    
    # 创建会话
    Session = sessionmaker(bind=engine)
    session = Session()
    
    try:
        # 创建默认管理员用户
        admin_user = session.query(UserEntity).filter(
            UserEntity.username == "admin",
            UserEntity.is_deleted == False
        ).first()
        
        if not admin_user:
            print("创建默认管理员用户...")
            admin = UserEntity()
            admin.user_id = f"U-{str(uuid4())[:8].upper()}"
            admin.username = "admin"
            admin.password_hash = hash_password("admin123")
            admin.email = "admin@testagent.com"
            admin.nickname = "管理员"
            admin.real_name = "系统管理员"
            admin.department = "技术部"
            admin.role = "admin"
            admin.created_at = datetime.now()
            admin.updated_at = datetime.now()
            
            session.add(admin)
            session.commit()
            print("管理员用户创建成功: username=admin, password=admin123")
        else:
            print("管理员用户已存在")
        
        # 创建测试用户
        test_user = session.query(UserEntity).filter(
            UserEntity.username == "test",
            UserEntity.is_deleted == False
        ).first()
        
        if not test_user:
            print("创建测试用户...")
            test = UserEntity()
            test.user_id = f"U-{str(uuid4())[:8].upper()}"
            test.username = "test"
            test.password_hash = hash_password("test123")
            test.email = "test@testagent.com"
            test.nickname = "测试用户"
            test.real_name = "测试员"
            test.department = "测试部"
            test.role = "user"
            test.created_at = datetime.now()
            test.updated_at = datetime.now()
            
            session.add(test)
            session.commit()
            print("测试用户创建成功: username=test, password=test123")
        else:
            print("测试用户已存在")
        
        # 预定义测试账号列表
        test_accounts = [
            {"username": "tester1", "password": "Test@123", "nickname": "测试工程师A", "real_name": "张三", "department": "质量保障部", "email": "tester1@testagent.com", "role": "user"},
            {"username": "tester2", "password": "Test@123", "nickname": "测试工程师B", "real_name": "李四", "department": "质量保障部", "email": "tester2@testagent.com", "role": "user"},
            {"username": "devlead", "password": "Dev@123", "nickname": "开发组长", "real_name": "王五", "department": "研发部", "email": "devlead@testagent.com", "role": "user"},
            {"username": "pmuser", "password": "Pm@123", "nickname": "产品经理", "real_name": "赵六", "department": "产品部", "email": "pmuser@testagent.com", "role": "user"},
            {"username": "ops", "password": "Ops@123", "nickname": "运维工程师", "real_name": "孙七", "department": "运维部", "email": "ops@testagent.com", "role": "user"},
        ]
        
        for acc in test_accounts:
            existing = session.query(UserEntity).filter(
                UserEntity.username == acc["username"],
                UserEntity.is_deleted == False
            ).first()
            if not existing:
                print(f"创建测试账号: {acc['username']}")
                u = UserEntity()
                u.user_id = f"U-{str(uuid4())[:8].upper()}"
                u.username = acc["username"]
                u.password_hash = hash_password(acc["password"])
                u.email = acc["email"]
                u.nickname = acc["nickname"]
                u.real_name = acc["real_name"]
                u.department = acc["department"]
                u.role = acc["role"]
                u.created_at = datetime.now()
                u.updated_at = datetime.now()
                session.add(u)
                session.commit()
                print(f"  账号创建成功: {acc['username']}/{acc['password']}")
            else:
                print(f"  账号已存在: {acc['username']}")
        
        print("用户初始化完成!")
        
    except Exception as e:
        session.rollback()
        print(f"初始化失败: {str(e)}")
        import traceback
        traceback.print_exc()
    finally:
        session.close()


if __name__ == "__main__":
    init_default_users()
