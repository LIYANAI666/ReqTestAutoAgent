"""
用户数据库实体模型
定义用户认证相关的SQLAlchemy实体类
"""
from sqlalchemy import Column, Integer, String, DateTime, Boolean, Index, JSON
from datetime import datetime

from data.database import Base


class UserEntity(Base):
    """用户实体"""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(50), unique=True, nullable=False)  # 如 U-001
    username = Column(String(32), unique=True, nullable=False)  # 用户名（登录用），4-32位
    email = Column(String(255), unique=True)  # 邮箱
    phone = Column(String(20))  # 手机号
    password_hash = Column(String(255), nullable=False)  # 密码哈希
    
    # 用户信息
    nickname = Column(String(100))  # 昵称/显示名
    real_name = Column(String(100))  # 真实姓名
    department = Column(String(100))  # 部门
    role = Column(String(50), default="user")  # 角色：admin/user/manager
    bio = Column(String(500))  # 个人简介
    avatar_url = Column(String(500))  # 头像URL
    
    # 状态
    is_active = Column(Boolean, default=True)  # 是否启用
    is_locked = Column(Boolean, default=False)  # 是否锁定
    failed_login_attempts = Column(Integer, default=0)  # 失败登录次数
    lock_time = Column(DateTime)  # 锁定时间
    
    # 元数据
    last_login_at = Column(DateTime)  # 最后登录时间
    last_login_ip = Column(String(50))  # 最后登录IP
    
    # 软删除
    is_deleted = Column(Boolean, default=False)
    deleted_at = Column(DateTime)
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
    
    # 索引
    __table_args__ = (
        Index('ix_users_username', 'username'),
        Index('ix_users_email', 'email'),
        Index('ix_users_phone', 'phone'),
        Index('ix_users_is_active', 'is_active'),
        Index('ix_users_is_locked', 'is_locked'),
        Index('ix_users_is_deleted', 'is_deleted'),
    )
    
    def __repr__(self):
        return f"<UserEntity(user_id={self.user_id}, username={self.username})>"
    
    def to_dict(self):
        """转换为字典（不包含密码）"""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "username": self.username,
            "email": self.email,
            "phone": self.phone,
            "nickname": self.nickname,
            "real_name": self.real_name,
            "department": self.department,
            "role": self.role,
            "bio": self.bio,
            "avatar_url": self.avatar_url,
            "is_active": self.is_active,
            "is_locked": self.is_locked,
            "last_login_at": self.last_login_at.isoformat() if self.last_login_at else None,
            "last_login_ip": self.last_login_ip,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }


class LoginLogEntity(Base):
    """登录日志实体"""
    __tablename__ = "login_logs"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(50), nullable=False)  # 用户ID
    username = Column(String(100), nullable=False)  # 登录用户名
    ip_address = Column(String(50))  # 登录IP
    user_agent = Column(String(500))  # 用户代理
    status = Column(String(20), nullable=False)  # 登录状态：success/failed
    error_message = Column(String(500))  # 错误信息
    login_at = Column(DateTime, default=datetime.now)  # 登录时间
    
    # 索引
    __table_args__ = (
        Index('ix_login_logs_user_id', 'user_id'),
        Index('ix_login_logs_username', 'username'),
        Index('ix_login_logs_status', 'status'),
        Index('ix_login_logs_login_at', 'login_at'),
    )
    
    def __repr__(self):
        return f"<LoginLogEntity(user_id={self.user_id}, status={self.status})>"
    
    def to_dict(self):
        """转换为字典"""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "username": self.username,
            "ip_address": self.ip_address,
            "user_agent": self.user_agent,
            "status": self.status,
            "error_message": self.error_message,
            "login_at": self.login_at.isoformat() if self.login_at else None
        }


class UserProfileDraftEntity(Base):
    """用户信息草稿实体 - 存储临时编辑，仅在点击"保存"后持久化到UserEntity"""
    __tablename__ = "user_profile_drafts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    # 注意：index=True 已自动创建同名索引 ix_user_profile_drafts_user_id，
    # 不可在 __table_args__ 中重复声明，否则 CREATE INDEX 会执行两次并报 already exists
    user_id = Column(String(50), unique=True, nullable=False, index=True)  # 每个用户仅一条草稿
    draft_data = Column(JSON)  # 临时编辑的字段（nickname, real_name, department, email, phone, bio等）
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    def __repr__(self):
        return f"<UserProfileDraftEntity(user_id={self.user_id})>"

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "draft_data": self.draft_data,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }


# 导出所有实体
__all__ = [
    "UserEntity",
    "LoginLogEntity",
    "UserProfileDraftEntity"
]
