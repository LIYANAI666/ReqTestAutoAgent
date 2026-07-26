"""
短信验证码服务
处理短信验证码的发送、验证和管理
"""
import random
import string
from datetime import datetime, timedelta
from typing import Optional, Dict, Any

from utils.redis_cache import cache_set, cache_get, cache_delete
from utils.cache_decorator import CacheKeyBuilder


class SmsService:
    """短信验证码服务类"""
    
    # 验证码有效期（分钟）
    CODE_EXPIRE_MINUTES = 5
    # 发送间隔（秒）
    SEND_INTERVAL_SECONDS = 60
    # 最大发送次数（每小时）
    MAX_SEND_PER_HOUR = 5
    
    @staticmethod
    def generate_code(length: int = 6) -> str:
        """
        生成验证码
        
        Args:
            length: 验证码长度，默认6位
        
        Returns:
            验证码字符串
        """
        return ''.join(random.choices(string.digits, k=length))
    
    @staticmethod
    def send_code(phone: str, captcha: Optional[str] = None) -> Dict[str, Any]:
        """
        发送短信验证码（模拟实现）
        
        Args:
            phone: 手机号
            captcha: 图形验证码（可选，注册时需要，格式为key:code）
        
        Returns:
            发送结果
        """
        # 如果提供了图形验证码，先验证图形验证码
        if captcha:
            from utils.captcha import CaptchaGenerator
            # 解析验证码格式（key:code）
            parts = captcha.split(':', 1)
            if len(parts) != 2:
                return {
                    "success": False,
                    "message": "图形验证码格式错误"
                }
            key, code = parts
            if not CaptchaGenerator.verify_captcha(key, code):
                return {
                    "success": False,
                    "message": "图形验证码错误"
                }
        
        # 检查发送频率
        rate_limit_key = CacheKeyBuilder.sms_rate_limit_key(phone)
        last_send_time = cache_get(rate_limit_key)
        
        if last_send_time:
            last_send = datetime.fromisoformat(last_send_time)
            if (datetime.now() - last_send).seconds < SmsService.SEND_INTERVAL_SECONDS:
                return {
                    "success": False,
                    "message": "发送过于频繁，请稍后再试"
                }
        
        # 检查每小时发送次数
        hourly_key = CacheKeyBuilder.sms_hourly_key(phone)
        send_count = cache_get(hourly_key)
        if send_count and int(send_count) >= SmsService.MAX_SEND_PER_HOUR:
            return {
                "success": False,
                "message": "每小时最多发送5次验证码"
            }
        
        # 生成验证码
        code = SmsService.generate_code()
        
        # 存储验证码（5分钟过期）
        code_key = CacheKeyBuilder.sms_code_key(phone)
        cache_set(code_key, code, ttl=SmsService.CODE_EXPIRE_MINUTES * 60)
        
        # 记录发送时间
        cache_set(rate_limit_key, datetime.now().isoformat(), ttl=SmsService.SEND_INTERVAL_SECONDS)
        
        # 更新发送次数（1小时过期）
        new_count = int(send_count) + 1 if send_count else 1
        cache_set(hourly_key, str(new_count), ttl=3600)
        
        # 模拟发送短信（实际项目中调用短信服务商API）
        print(f"[模拟] 发送验证码 {code} 到手机号 {phone}")
        
        return {
            "success": True,
            "message": "验证码发送成功",
            "data": {
                "phone": phone,
                "expire_in": SmsService.CODE_EXPIRE_MINUTES * 60
            }
        }
    
    @staticmethod
    def verify_code(phone: str, code: str) -> bool:
        """
        验证短信验证码
        
        Args:
            phone: 手机号
            code: 验证码
        
        Returns:
            是否验证通过
        """
        code_key = CacheKeyBuilder.sms_code_key(phone)
        cached_code = cache_get(code_key)
        
        if not cached_code:
            return False
        
        # 验证成功后删除验证码（防止重复使用）
        if cached_code == code:
            cache_delete(code_key)
            return True
        
        return False
    
    @staticmethod
    def send_email_code(email: str) -> Dict[str, Any]:
        """
        发送邮箱验证码（模拟实现）
        
        Args:
            email: 邮箱地址
        
        Returns:
            发送结果
        """
        # 检查发送频率
        rate_limit_key = CacheKeyBuilder.email_rate_limit_key(email)
        last_send_time = cache_get(rate_limit_key)
        
        if last_send_time:
            last_send = datetime.fromisoformat(last_send_time)
            if (datetime.now() - last_send).seconds < SmsService.SEND_INTERVAL_SECONDS:
                return {
                    "success": False,
                    "message": "发送过于频繁，请稍后再试"
                }
        
        # 检查每小时发送次数
        hourly_key = CacheKeyBuilder.email_hourly_key(email)
        send_count = cache_get(hourly_key)
        if send_count and int(send_count) >= SmsService.MAX_SEND_PER_HOUR:
            return {
                "success": False,
                "message": "每小时最多发送5次验证码"
            }
        
        # 生成验证码
        code = SmsService.generate_code()
        
        # 存储验证码（5分钟过期）
        code_key = CacheKeyBuilder.email_code_key(email)
        cache_set(code_key, code, ttl=SmsService.CODE_EXPIRE_MINUTES * 60)
        
        # 记录发送时间
        cache_set(rate_limit_key, datetime.now().isoformat(), ttl=SmsService.SEND_INTERVAL_SECONDS)
        
        # 更新发送次数（1小时过期）
        new_count = int(send_count) + 1 if send_count else 1
        cache_set(hourly_key, str(new_count), ttl=3600)
        
        # 模拟发送邮件（实际项目中调用邮件服务商API）
        print(f"[模拟] 发送验证码 {code} 到邮箱 {email}")
        
        return {
            "success": True,
            "message": "验证码发送成功",
            "data": {
                "email": email,
                "expire_in": SmsService.CODE_EXPIRE_MINUTES * 60
            }
        }
    
    @staticmethod
    def verify_email_code(email: str, code: str) -> bool:
        """
        验证邮箱验证码
        
        Args:
            email: 邮箱地址
            code: 验证码
        
        Returns:
            是否验证通过
        """
        code_key = CacheKeyBuilder.email_code_key(email)
        cached_code = cache_get(code_key)
        
        if not cached_code:
            return False
        
        # 验证成功后删除验证码（防止重复使用）
        if cached_code == code:
            cache_delete(code_key)
            return True
        
        return False
