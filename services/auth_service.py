"""
认证服务
处理用户登录、认证相关业务逻辑
"""
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
from uuid import uuid4

from sqlalchemy.orm import Session

from data.repositories.user_repository import UserRepository
from utils.redis_cache import cache_set, cache_get, cache_delete
from utils.cache_decorator import CacheKeyBuilder
from services.sms_service import SmsService


class AuthService:
    """认证服务类"""
    
    def __init__(self, db: Session):
        self.user_repo = UserRepository(db)
    
    def login(self, username: str, password: str, ip_address: str = None, 
              user_agent: str = None) -> Dict[str, Any]:
        """
        用户登录（用户名+密码）
        
        Args:
            username: 用户名
            password: 密码
            ip_address: 客户端IP地址
            user_agent: 用户代理
        
        Returns:
            登录结果字典，包含用户信息和token
        """
        # 先检查用户是否存在
        user = self.user_repo.get_by_username(username)
        
        if not user:
            # 用户不存在
            self.user_repo.record_login(
                user_id="unknown",
                username=username,
                ip_address=ip_address or "",
                user_agent=user_agent or "",
                status="failed",
                error_message="用户不存在"
            )
            
            return {
                "success": False,
                "message": "用户未注册，请先注册",
                "data": None,
                "need_register": True
            }
        
        # 用户存在，验证密码
        user = self.user_repo.verify_password(username, password)
        
        if not user:
            # 密码错误或账号锁定
            self.user_repo.record_login(
                user_id="unknown",
                username=username,
                ip_address=ip_address or "",
                user_agent=user_agent or "",
                status="failed",
                error_message="密码错误"
            )
            
            return {
                "success": False,
                "message": "用户名或密码错误",
                "data": None,
                "need_register": False
            }
        
        return self._complete_login(user, ip_address, user_agent)
    
    def login_by_phone(self, phone: str, code: str, ip_address: str = None, 
                       user_agent: str = None) -> Dict[str, Any]:
        """
        用户登录（手机号+验证码）
        
        Args:
            phone: 手机号
            code: 验证码
            ip_address: 客户端IP地址
            user_agent: 用户代理
        
        Returns:
            登录结果字典，包含用户信息和token
        """
        # 验证验证码
        if not SmsService.verify_code(phone, code):
            return {
                "success": False,
                "message": "验证码无效或已过期",
                "data": None
            }
        
        # 根据手机号查找用户
        user = self.user_repo.get_by_phone(phone)
        
        if not user:
            return {
                "success": False,
                "message": "该手机号未注册",
                "data": None
            }
        
        if not user.is_active:
            return {
                "success": False,
                "message": "账号已被禁用",
                "data": None
            }
        
        return self._complete_login(user, ip_address, user_agent)
    
    def login_by_email(self, email: str, password: str, code: str = None, 
                       ip_address: str = None, user_agent: str = None) -> Dict[str, Any]:
        """
        用户登录（邮箱+密码+可选验证码）
        
        Args:
            email: 邮箱地址
            password: 密码
            code: 验证码（可选）
            ip_address: 客户端IP地址
            user_agent: 用户代理
        
        Returns:
            登录结果字典，包含用户信息和token
        """
        # 根据邮箱查找用户
        user = self.user_repo.get_by_email(email)
        
        if not user:
            return {
                "success": False,
                "message": "该邮箱未注册",
                "data": None
            }
        
        # 验证密码
        if not self.user_repo.verify_password_by_email(email, password):
            return {
                "success": False,
                "message": "邮箱或密码错误",
                "data": None
            }
        
        # 如果要求验证码，验证验证码
        if code:
            if not SmsService.verify_email_code(email, code):
                return {
                    "success": False,
                    "message": "验证码无效或已过期",
                    "data": None
                }
        
        return self._complete_login(user, ip_address, user_agent)
    
    def _complete_login(self, user, ip_address: str = None, user_agent: str = None) -> Dict[str, Any]:
        """
        完成登录流程（通用逻辑）
        
        Args:
            user: 用户实体
            ip_address: 客户端IP地址
            user_agent: 用户代理
        
        Returns:
            登录结果字典，包含用户信息和token
        """
        # 记录成功日志
        self.user_repo.record_login(
            user_id=user.user_id,
            username=user.username,
            ip_address=ip_address or "",
            user_agent=user_agent or "",
            status="success"
        )
        
        # 更新最后登录信息
        self.user_repo.update_last_login(user.user_id, ip_address or "")
        
        # 生成token（简单实现，实际应使用JWT）
        token = self._generate_token(user.user_id)
        
        # 缓存token和用户信息
        token_key = CacheKeyBuilder.token_key(token)
        user_key = CacheKeyBuilder.user_key(user.user_id)
        
        cache_set(token_key, user.to_dict(), ttl=24*3600)  # 24小时
        cache_set(user_key, user.to_dict(), ttl=24*3600)
        
        return {
            "success": True,
            "message": "登录成功",
            "data": {
                "user": user.to_dict(),
                "token": token,
                "expires_at": (datetime.now() + timedelta(hours=24)).isoformat()
            }
        }
    
    def verify_token(self, token: str) -> Optional[Dict[str, Any]]:
        """
        验证token
        
        Args:
            token: 访问令牌
        
        Returns:
            用户信息（如果token有效），否则返回None
        """
        # 首先尝试从缓存获取
        token_key = CacheKeyBuilder.token_key(token)
        cached_user = cache_get(token_key)
        
        if cached_user:
            return cached_user
        
        # 缓存未命中，从数据库验证
        try:
            parts = token.split('.')
            if len(parts) != 2:
                return None
            
            user_id = parts[0]
            user = self.user_repo.get_by_id(user_id)
            
            if user and user.is_active:
                user_data = user.to_dict()
                # 缓存用户信息
                cache_set(token_key, user_data, 3600)
                return user_data
            return None
        except Exception:
            return None
    
    def update_user(self, token: str, update_data: dict) -> Optional[Dict[str, Any]]:
        """更新用户个人信息"""
        user_data = self.verify_token(token)
        if not user_data:
            return None
        
        user = self.user_repo.get_by_id(user_data.get('user_id'))
        if not user:
            return None
        
        updatable_fields = ['username', 'nickname', 'real_name', 'department', 'email', 'phone', 'bio', 'avatar_url']
        for field in updatable_fields:
            if field in update_data and update_data[field] is not None:
                setattr(user, field, update_data[field])
        
        user.updated_at = datetime.now()
        self.user_repo.session.commit()
        self.user_repo.session.refresh(user)
        
        result = user.to_dict()
        # 更新缓存
        token_key = CacheKeyBuilder.token_key(token)
        cache_set(token_key, result, 3600)
        return result
    
    def change_password(self, token: str, old_password: str, new_password: str) -> Optional[Dict[str, Any]]:
        """修改用户密码"""
        import bcrypt
        
        user_data = self.verify_token(token)
        if not user_data:
            return None
        
        user = self.user_repo.get_by_id(user_data.get('user_id'))
        if not user:
            return None
        
        # 验证旧密码
        if not bcrypt.checkpw(old_password.encode('utf-8'), user.password_hash.encode('utf-8')):
            return {"success": False, "message": "旧密码错误"}
        
        # 验证新密码格式
        from utils.validators import validate_password, ValidationError
        try:
            validate_password(new_password, user.username)
        except ValidationError as e:
            return {"success": False, "message": str(e)}
        except Exception as e:
            return {"success": False, "message": f"新密码不符合要求: {str(e)}"}
        
        # 更新密码
        hashed = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        user.password_hash = hashed
        user.updated_at = datetime.now()
        self.user_repo.session.commit()
        
        return {"success": True, "message": "密码修改成功"}
    
    def logout(self, user_id: str, token: str = None):
        """
        用户登出
        
        Args:
            user_id: 用户ID
            token: 访问令牌
        """
        # 清除缓存
        if token:
            token_key = CacheKeyBuilder.token_key(token)
            cache_delete(token_key)
        
        user_key = CacheKeyBuilder.user_key(user_id)
        cache_delete(user_key)
    
    def _generate_token(self, user_id: str) -> str:
        """
        生成访问令牌
        
        Args:
            user_id: 用户ID
        
        Returns:
            访问令牌
        """
        # 简单实现：用户ID + 随机字符串
        # 实际生产环境应使用JWT
        return f"{user_id}.{str(uuid4()).replace('-', '')}"
