"""
用户注册服务
处理用户注册、用户名密码验证、创建用户等功能
"""
import re
from typing import Tuple, Optional
from datetime import datetime
from sqlalchemy.orm import Session
import bcrypt

from data.entities.user_entity import UserEntity
from utils.validators import UsernameValidator, PasswordValidator, ValidationError
from utils.logger import get_logger
from utils.redis_cache import cache_get, cache_delete

logger = get_logger(__name__)


class RegistrationService:
    """用户注册服务"""
    
    @staticmethod
    def validate_registration_data(
        username: Optional[str],
        password: str,
        email: Optional[str] = None,
        phone: Optional[str] = None
    ) -> Tuple[bool, Optional[str]]:
        """
        验证注册数据
        
        Args:
            username: 用户名（可选，与email二选一）
            password: 密码
            email: 邮箱（可选，与username二选一）
            phone: 手机号（可选）
        
        Returns:
            (是否有效，错误消息)
        """
        # 1. 验证用户名（如果提供）
        if username:
            is_valid, error_msg = UsernameValidator.validate(username)
            if not is_valid:
                return False, error_msg
        
        # 2. 验证邮箱（如果提供）
        if email:
            if not RegistrationService._validate_email(email):
                return False, "邮箱格式不正确"
        
        # 3. 验证手机号（如果提供）
        if phone:
            if not RegistrationService._validate_phone(phone):
                return False, "手机号格式不正确"
        
        # 4. 验证密码
        # 密码不能包含用户名或邮箱
        check_value = username if username else email
        is_valid, error_msg = PasswordValidator.validate(password, check_value)
        if not is_valid:
            return False, error_msg
        
        return True, None
    
    @staticmethod
    def _validate_email(email: str) -> bool:
        """验证邮箱格式"""
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return bool(re.match(pattern, email))
    
    @staticmethod
    def _validate_phone(phone: str) -> bool:
        """验证手机号格式"""
        # 中国大陆手机号：11 位，以 1 开头，第二位为 3-9
        pattern = r'^1[3-9]\d{9}$'
        return bool(re.match(pattern, phone))
    
    @staticmethod
    def verify_sms_code(phone: str, code: str) -> Tuple[bool, Optional[str]]:
        """
        验证短信验证码
        
        Args:
            phone: 手机号
            code: 验证码
        
        Returns:
            (是否有效，错误消息)
        """
        cache_key = f"sms_code:{phone}"
        cached_code = cache_get(cache_key)
        
        if not cached_code:
            return False, "验证码已过期，请重新获取"
        
        if cached_code != code:
            return False, "验证码错误"
        
        # 验证成功后删除验证码（一次性使用）
        cache_delete(cache_key)
        
        return True, None
    
    @staticmethod
    def check_username_exists(db: Session, username: str) -> bool:
        """
        检查用户名是否已存在
        
        Args:
            db: 数据库会话
            username: 用户名
        
        Returns:
            是否存在
        """
        user = db.query(UserEntity).filter(
            UserEntity.username == username,
            UserEntity.is_deleted == False
        ).first()
        return user is not None
    
    @staticmethod
    def check_email_exists(db: Session, email: str) -> bool:
        """
        检查邮箱是否已存在
        
        Args:
            db: 数据库会话
            email: 邮箱
        
        Returns:
            是否存在
        """
        user = db.query(UserEntity).filter(
            UserEntity.email == email,
            UserEntity.is_deleted == False
        ).first()
        return user is not None
    
    @staticmethod
    def check_phone_exists(db: Session, phone: str) -> bool:
        """
        检查手机号是否已存在
        
        Args:
            db: 数据库会话
            phone: 手机号
        
        Returns:
            是否存在
        """
        user = db.query(UserEntity).filter(
            UserEntity.phone == phone,
            UserEntity.is_deleted == False
        ).first()
        return user is not None
    
    @staticmethod
    def hash_password(password: str) -> str:
        """
        对密码进行哈希
        
        Args:
            password: 明文密码
        
        Returns:
            哈希后的密码
        """
        return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    
    @staticmethod
    def generate_user_id() -> str:
        """
        生成用户 ID
        
        Returns:
            用户 ID（格式：U-随机字符串）
        """
        import uuid
        random_str = str(uuid.uuid4())[:8].upper()
        return f"U-{random_str}"
    
    @staticmethod
    def create_user(
        db: Session,
        phone: str,
        sms_code: str,
        password: str,
        username: Optional[str] = None,
        email: Optional[str] = None,
        nickname: Optional[str] = None,
        real_name: Optional[str] = None,
        department: Optional[str] = None,
        role: str = "user"
    ) -> Tuple[Optional[UserEntity], Optional[str]]:
        """
        创建用户（手机号+短信验证码注册）
        
        Args:
            db: 数据库会话
            phone: 手机号
            sms_code: 短信验证码
            password: 密码
            username: 用户名（可选，与email二选一）
            email: 邮箱（可选，与username二选一）
            nickname: 昵称
            real_name: 真实姓名
            department: 部门
            role: 角色
        
        Returns:
            (用户实体，错误消息)
        """
        try:
            logger.info(f"开始注册流程，phone={phone}, username={username}, email={email}")
            
            # 1. 验证手机号格式
            if not RegistrationService._validate_phone(phone):
                logger.warning(f"注册失败：手机号格式不正确，phone={phone}")
                return None, "手机号格式不正确"
            
            # 2. 先检查手机号是否已存在（优化：避免无效验证码浪费）
            if RegistrationService.check_phone_exists(db, phone):
                logger.warning(f"注册失败：手机号已被注册，phone={phone}")
                return None, ("手机号已被注册", "exists")
            
            # 3. 验证短信验证码
            is_valid, error_msg = RegistrationService.verify_sms_code(phone, sms_code)
            if not is_valid:
                logger.warning(f"注册失败：验证码验证失败，phone={phone}, error={error_msg}")
                return None, error_msg
            
            # 4. 验证用户名或邮箱必须提供一个
            if not username and not email:
                logger.warning(f"注册失败：未提供用户名或邮箱，phone={phone}")
                return None, "请设置用户名或邮箱作为登录账号"
            
            # 5. 验证注册数据
            is_valid, error_msg = RegistrationService.validate_registration_data(
                username, password, email, phone
            )
            if not is_valid:
                logger.warning(f"注册失败：数据验证失败，phone={phone}, error={error_msg}")
                return None, error_msg
            
            # 6. 检查用户名是否已存在
            if username and RegistrationService.check_username_exists(db, username):
                logger.warning(f"注册失败：用户名已存在，username={username}")
                return None, ("用户名已存在", "exists")
            
            # 7. 检查邮箱是否已存在
            if email and RegistrationService.check_email_exists(db, email):
                logger.warning(f"注册失败：邮箱已被注册，email={email}")
                return None, ("邮箱已被注册", "exists")
            
            # 8. 创建用户
            # 使用用户名或邮箱作为登录账号
            login_username = username if username else email
            password_hash = RegistrationService.hash_password(password)
            user_id = RegistrationService.generate_user_id()
            
            user = UserEntity(
                user_id=user_id,
                username=login_username,
                password_hash=password_hash,
                email=email,
                phone=phone,
                nickname=nickname or login_username,
                real_name=real_name,
                department=department,
                role=role,
                is_active=True,
                is_locked=False,
                failed_login_attempts=0,
                is_deleted=False
            )
            
            db.add(user)
            db.commit()
            db.refresh(user)
            
            logger.info(f"用户注册成功：{login_username}, user_id={user_id}")
            return user, None
            
        except Exception as e:
            db.rollback()
            logger.error(f"创建用户失败：phone={phone}, error={str(e)}")
            return None, f"创建用户失败：{str(e)}"
    
    @staticmethod
    def create_user_by_email(
        db: Session,
        email: str,
        password: str,
        username: Optional[str] = None,
        nickname: Optional[str] = None,
        real_name: Optional[str] = None,
        department: Optional[str] = None,
        role: str = "user"
    ) -> Tuple[Optional[UserEntity], Optional[str]]:
        """
        创建用户（邮箱+密码注册，无需短信验证码）
        
        简化注册流程，降低用户注册门槛
        
        Args:
            db: 数据库会话
            email: 邮箱
            password: 密码
            username: 用户名（可选，不提供则自动使用邮箱前缀）
            nickname: 昵称
            real_name: 真实姓名
            department: 部门
            role: 角色
        
        Returns:
            (用户实体，错误消息)
        """
        try:
            logger.info(f"开始邮箱注册流程，email={email}, username={username}")
            
            # 1. 验证邮箱格式
            if not RegistrationService._validate_email(email):
                logger.warning(f"邮箱注册失败：邮箱格式不正确，email={email}")
                return None, "邮箱格式不正确"
            
            # 2. 检查邮箱是否已存在
            if RegistrationService.check_email_exists(db, email):
                logger.warning(f"邮箱注册失败：邮箱已被注册，email={email}")
                return None, ("邮箱已被注册", "exists")
            
            # 3. 自动生成用户名（如果未提供）
            if not username:
                username = email.split('@')[0]
                # 确保用户名唯一
                base_username = username
                counter = 1
                while RegistrationService.check_username_exists(db, username):
                    username = f"{base_username}{counter}"
                    counter += 1
            
            # 4. 检查用户名是否已存在
            if RegistrationService.check_username_exists(db, username):
                logger.warning(f"邮箱注册失败：用户名已存在，username={username}")
                return None, ("用户名已存在", "exists")
            
            # 5. 验证密码
            is_valid, error_msg = PasswordValidator.validate(password, username)
            if not is_valid:
                logger.warning(f"邮箱注册失败：密码验证失败，error={error_msg}")
                return None, error_msg
            
            # 6. 创建用户
            password_hash = RegistrationService.hash_password(password)
            user_id = RegistrationService.generate_user_id()
            
            user = UserEntity(
                user_id=user_id,
                username=username,
                password_hash=password_hash,
                email=email,
                phone=None,
                nickname=nickname or username,
                real_name=real_name,
                department=department,
                role=role,
                is_active=True,
                is_locked=False,
                failed_login_attempts=0,
                is_deleted=False
            )
            
            db.add(user)
            db.commit()
            db.refresh(user)
            
            logger.info(f"邮箱注册成功：{username}, email={email}, user_id={user_id}")
            return user, None
            
        except Exception as e:
            db.rollback()
            logger.error(f"邮箱注册失败：email={email}, error={str(e)}")
            return None, f"创建用户失败：{str(e)}"


def validate_and_register_user(
    db: Session,
    username: str,
    password: str,
    email: Optional[str] = None,
    phone: Optional[str] = None,
    nickname: Optional[str] = None,
    real_name: Optional[str] = None,
    department: Optional[str] = None
) -> Tuple[Optional[UserEntity], Optional[str]]:
    """
    验证并注册用户（便捷函数）
    
    Args:
        db: 数据库会话
        username: 用户名
        password: 密码
        email: 邮箱
        phone: 手机号
        nickname: 昵称
        real_name: 真实姓名
        department: 部门
    
    Returns:
        (用户实体，错误消息)
    """
    return RegistrationService.create_user(
        db=db,
        username=username,
        password=password,
        email=email,
        phone=phone,
        nickname=nickname,
        real_name=real_name,
        department=department
    )
