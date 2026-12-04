"""
用户数据访问层
提供用户相关的数据库操作
"""
from typing import Optional
from datetime import datetime, timedelta
from uuid import uuid4
import secrets
import time
import bcrypt

from sqlalchemy.orm import Session
from sqlalchemy.exc import OperationalError, IntegrityError

from data.entities.user_entity import UserEntity, LoginLogEntity
from utils.validators import validate_username, validate_password, ValidationError


class UserRepository:
    """用户数据访问类"""
    
    def __init__(self, session: Session):
        self.session = session
    
    def _safe_commit(self, max_retries: int = 5, base_delay: float = 0.1):
        """带重试的安全提交，兼容SQLite并发写入冲突"""
        for attempt in range(max_retries):
            try:
                self.session.commit()
                return
            except OperationalError as e:
                self.session.rollback()
                if "database is locked" in str(e).lower() and attempt < max_retries - 1:
                    delay = base_delay * (attempt + 1)
                    time.sleep(delay)
                    continue
                raise
            except Exception:
                self.session.rollback()
                raise

    def _raw_commit(self):
        """直接提交（不使用safe_commit，避免递归）"""
        self.session.commit()
    
    def get_by_id(self, user_id: str) -> Optional[UserEntity]:
        """根据用户ID获取用户"""
        return self.session.query(UserEntity).filter(
            UserEntity.user_id == user_id,
            UserEntity.is_deleted == False
        ).first()
    
    def get_by_username(self, username: str) -> Optional[UserEntity]:
        """根据用户名获取用户"""
        return self.session.query(UserEntity).filter(
            UserEntity.username == username,
            UserEntity.is_deleted == False
        ).first()
    
    def get_by_email(self, email: str) -> Optional[UserEntity]:
        """根据邮箱获取用户"""
        return self.session.query(UserEntity).filter(
            UserEntity.email == email,
            UserEntity.is_deleted == False
        ).first()
    
    def get_by_phone(self, phone: str) -> Optional[UserEntity]:
        """根据手机号获取用户"""
        return self.session.query(UserEntity).filter(
            UserEntity.phone == phone,
            UserEntity.is_deleted == False
        ).first()
    
    def verify_password_by_email(self, email: str, password: str) -> bool:
        """根据邮箱验证密码"""
        user = self.get_by_email(email)
        if not user:
            return False
        
        # 检查用户状态
        if not user.is_active:
            return False
        if user.is_locked:
            # 检查锁定是否过期（默认锁定5分钟）
            if user.lock_time and datetime.now() > user.lock_time + timedelta(minutes=5):
                user.is_locked = False
                user.failed_login_attempts = 0
                user.lock_time = None
                self._safe_commit()
            else:
                return False
        
        # 验证密码（使用bcrypt）
        if bcrypt.checkpw(password.encode('utf-8'), user.password_hash.encode('utf-8')):
            # 重置失败次数
            user.failed_login_attempts = 0
            self._safe_commit()
            return True
        
        # 密码错误，增加失败次数
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= 5:
            user.is_locked = True
            user.lock_time = datetime.now()
        self._safe_commit()
        
        return False
    
    def create(self, username: str, password: str, **kwargs) -> UserEntity:
        """创建新用户"""
        # 验证用户名和密码
        try:
            validated_username = validate_username(username)
            validated_password = validate_password(password, username)
        except ValidationError as e:
            raise ValueError(str(e))
        
        user = UserEntity()
        user.user_id = f"U-{str(uuid4())[:8].upper()}"
        user.username = validated_username
        user.password_hash = self._hash_password(validated_password)
        
        # 设置可选字段
        if 'email' in kwargs:
            user.email = kwargs['email']
        if 'phone' in kwargs:
            user.phone = kwargs['phone']
        if 'nickname' in kwargs:
            user.nickname = kwargs['nickname']
        if 'real_name' in kwargs:
            user.real_name = kwargs['real_name']
        if 'department' in kwargs:
            user.department = kwargs['department']
        if 'role' in kwargs:
            user.role = kwargs['role']
        
        self.session.add(user)
        self._safe_commit()
        self.session.refresh(user)
        
        return user

    # 访客账号的固定主键：保证「跳过登录」反复调用只创建一个账号
    GUEST_USER_ID = "U-GUEST0001"

    def get_or_create_guest(self, username: str = "guest") -> UserEntity:
        """取或建访客账号。

        访客是系统账号，用户名落在 ``SENSITIVE_WORDS`` 里，不能走 ``create()`` 的
        用户名/密码校验，因此直接构造实体。口令用随机串哈希，任何密码都登不进这个
        账号，只能通过 ``/api/v1/auth/guest`` 换取 token。
        """
        user = self.get_by_username(username)
        if user is not None:
            return user
        user = self.get_by_id(self.GUEST_USER_ID)
        if user is not None:
            return user

        user = UserEntity()
        user.user_id = self.GUEST_USER_ID
        user.username = username
        user.password_hash = self._hash_password(secrets.token_urlsafe(32))
        user.nickname = "访客"
        user.real_name = "访客"
        user.role = "guest"
        user.department = "访客体验"
        user.is_active = True
        self.session.add(user)
        try:
            self._safe_commit()
        except IntegrityError:
            # 并发下另一个请求刚建好，回读即可
            self.session.rollback()
            existing = self.get_by_username(username) or self.get_by_id(self.GUEST_USER_ID)
            if existing is None:
                raise
            return existing
        self.session.refresh(user)
        return user
    
    def update(self, user_id: str, **kwargs) -> Optional[UserEntity]:
        """更新用户信息"""
        user = self.get_by_id(user_id)
        if not user:
            return None
        
        if 'username' in kwargs:
            user.username = kwargs['username']
        if 'email' in kwargs:
            user.email = kwargs['email']
        if 'phone' in kwargs:
            user.phone = kwargs['phone']
        if 'nickname' in kwargs:
            user.nickname = kwargs['nickname']
        if 'real_name' in kwargs:
            user.real_name = kwargs['real_name']
        if 'department' in kwargs:
            user.department = kwargs['department']
        if 'role' in kwargs:
            user.role = kwargs['role']
        if 'is_active' in kwargs:
            user.is_active = kwargs['is_active']
        
        user.updated_at = datetime.now()
        self._safe_commit()
        self.session.refresh(user)
        
        return user
    
    def update_password(self, user_id: str, new_password: str) -> bool:
        """更新密码"""
        user = self.get_by_id(user_id)
        if not user:
            return False
        
        # 验证新密码
        try:
            validated_password = validate_password(new_password, user.username)
        except ValidationError as e:
            raise ValueError(str(e))
        
        user.password_hash = self._hash_password(validated_password)
        user.updated_at = datetime.now()
        self._safe_commit()
        
        return True
    
    def verify_password(self, username: str, password: str) -> Optional[UserEntity]:
        """验证密码并返回用户（如果验证成功）"""
        user = self.get_by_username(username)
        if not user:
            return None
        
        # 检查用户状态
        if not user.is_active:
            return None
        if user.is_locked:
            # 检查锁定是否过期（默认锁定5分钟）
            if user.lock_time and datetime.now() > user.lock_time + timedelta(minutes=5):
                user.is_locked = False
                user.failed_login_attempts = 0
                user.lock_time = None
                self._safe_commit()
            else:
                return None
        
        # 验证密码（使用bcrypt）
        if bcrypt.checkpw(password.encode('utf-8'), user.password_hash.encode('utf-8')):
            # 重置失败次数
            user.failed_login_attempts = 0
            self._safe_commit()
            return user
        
        # 密码错误，增加失败次数
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= 5:
            user.is_locked = True
            user.lock_time = datetime.now()
        self._safe_commit()
        
        return None
    
    def record_login(self, user_id: str, username: str, ip_address: str, 
                     user_agent: str, status: str, error_message: str = None):
        """记录登录日志"""
        log = LoginLogEntity()
        log.user_id = user_id
        log.username = username
        log.ip_address = ip_address
        log.user_agent = user_agent
        log.status = status
        log.error_message = error_message
        
        self.session.add(log)
        self._safe_commit()
    
    def update_last_login(self, user_id: str, ip_address: str):
        """更新最后登录信息"""
        user = self.get_by_id(user_id)
        if user:
            user.last_login_at = datetime.now()
            user.last_login_ip = ip_address
            self._safe_commit()
    
    def _hash_password(self, password: str) -> str:
        """密码哈希（使用bcrypt）"""
        return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
