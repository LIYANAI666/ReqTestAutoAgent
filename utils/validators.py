"""
用户名和密码验证工具
提供用户名和密码的安全验证功能
"""
import re
from typing import List, Tuple, Optional


class UsernameValidator:
    """用户名验证器"""
    
    # 敏感词列表（完全匹配）
    SENSITIVE_WORDS = [
        'admin', 'root', 'super', 'test', 'guest', 
        'system', 'master', 'owner', 'null', 'undefined',
        'anonymous', 'user', 'demo', 'temp', 'default'
    ]
    
    # 系统关键字
    SYSTEM_KEYWORDS = [
        'select', 'insert', 'update', 'delete', 'drop', 'create',
        'alter', 'truncate', 'union', 'exec', 'script', 'javascript',
        'iframe', 'object', 'embed', 'eval', 'expression'
    ]
    
    @staticmethod
    def validate(username: str) -> Tuple[bool, Optional[str]]:
        """
        验证用户名
        
        Args:
            username: 用户名
        
        Returns:
            (是否有效，错误消息)
        """
        if not username:
            return False, "用户名不能为空"
        
        # 1. 检查长度
        if len(username) < 4:
            return False, "用户名长度不能少于 4 位"
        if len(username) > 32:
            return False, "用户名长度不能超过 32 位"
        
        # 2. 检查字符规则
        # 允许：大小写字母、数字、下划线、短横
        # 禁止：空格、中文、特殊符号、emoji
        if not re.match(r'^[a-zA-Z0-9_-]+$', username):
            return False, "用户名只能包含字母、数字、下划线和短横"
        
        # 3. 检查是否包含中文
        if any('\u4e00' <= char <= '\u9fff' for char in username):
            return False, "用户名不能包含中文字符"
        
        # 4. 检查是否包含 emoji
        emoji_pattern = re.compile(
            "["
            "\U0001F600-\U0001F64F"  # emoticons
            "\U0001F300-\U0001F5FF"  # symbols & pictographs
            "\U0001F680-\U0001F6FF"  # transport & map symbols
            "\U0001F1E0-\U0001F1FF"  # flags
            "\U00002702-\U000027B0"
            "\U000024C2-\U0001F251"
            "]+"
        )
        if emoji_pattern.search(username):
            return False, "用户名不能包含表情符号"
        
        # 5. 检查是否纯数字
        if username.isdigit():
            return False, "用户名不能纯数字"
        
        # 6. 检查是否纯字母（长度小于 6 的纯字母不允许）
        if username.isalpha() and len(username) < 6:
            return False, "用户名不能纯字母（至少 6 位）"
        
        # 7. 检查敏感词（只检查完全匹配）
        username_lower = username.lower()
        for word in UsernameValidator.SENSITIVE_WORDS:
            if username_lower == word:
                return False, f"用户名不能使用敏感词：{word}"
        
        # 8. 检查系统关键字
        for keyword in UsernameValidator.SYSTEM_KEYWORDS:
            if keyword in username_lower:
                return False, f"用户名不能包含系统关键字：{keyword}"
        
        # 9. 检查是否以下划线或短横开头/结尾
        if username.startswith('_') or username.startswith('-'):
            return False, "用户名不能以下划线或短横开头"
        if username.endswith('_') or username.endswith('-'):
            return False, "用户名不能以下划线或短横结尾"
        
        # 10. 检查连续的下划线或短横
        if '__' in username or '--' in username:
            return False, "用户名不能包含连续的下划线或短横"
        
        return True, None
    
    @staticmethod
    def sanitize(username: str) -> str:
        """
        清理用户名（移除非法字符）
        
        Args:
            username: 原始用户名
        
        Returns:
            清理后的用户名
        """
        # 只保留允许的字符
        sanitized = re.sub(r'[^a-zA-Z0-9_-]', '', username)
        # 移除开头和结尾的下划线和短横
        sanitized = sanitized.strip('_-')
        # 移除连续的下划线和短横
        sanitized = re.sub(r'_{2,}', '_', sanitized)
        sanitized = re.sub(r'-{2,}', '-', sanitized)
        return sanitized


class PasswordValidator:
    """密码验证器"""
    
    @staticmethod
    def validate(password: str, username: str = None) -> Tuple[bool, Optional[str]]:
        """
        验证密码
        
        Args:
            password: 密码
            username: 用户名（用于检查密码是否包含用户名）
        
        Returns:
            (是否有效，错误消息)
        """
        if not password:
            return False, "密码不能为空"
        
        # 1. 检查长度
        if len(password) < 8:
            return False, "密码长度不能少于 8 位"
        if len(password) > 128:
            return False, "密码长度不能超过 128 位"
        
        # 2. 检查是否包含用户名
        if username and len(username) >= 4 and username.lower() in password.lower():
            return False, "密码不能包含用户名"
        
        # 3. 检查字符复杂度
        # 至少包含大小写字母、数字、特殊字符中的 2 种
        complexity_score = 0
        if re.search(r'[a-z]', password):
            complexity_score += 1  # 小写字母
        if re.search(r'[A-Z]', password):
            complexity_score += 1  # 大写字母
        if re.search(r'[0-9]', password):
            complexity_score += 1  # 数字
        if re.search(r'[!@#$%^&*()_+\-=\[\]{};:"\\|,.<>/?]', password):
            complexity_score += 1  # 特殊字符
        
        if complexity_score < 2:
            return False, "密码强度不足，建议包含大小写字母、数字和特殊字符"
        
        # 4. 检查常见弱密码
        weak_passwords = [
            '123456', '12345678', 'password', 'qwerty',
            'abc123', '111111', '123123', 'admin',
            'root', 'test', 'guest', '123456789',
            '1234567890', '1234567', '12345678910'
        ]
        if password.lower() in weak_passwords:
            return False, "密码过于简单，请使用更复杂的密码"
        
        # 5. 检查连续重复字符
        if len(set(password)) < 4:
            return False, "密码不能包含过多重复字符"
        
        return True, None
    
    @staticmethod
    def get_strength(password: str) -> str:
        """
        获取密码强度
        
        Args:
            password: 密码
        
        Returns:
            强度等级：weak, medium, strong, very_strong
        """
        if len(password) < 8:
            return "weak"
        
        complexity_score = 0
        if re.search(r'[a-z]', password):
            complexity_score += 1
        if re.search(r'[A-Z]', password):
            complexity_score += 1
        if re.search(r'[0-9]', password):
            complexity_score += 1
        if re.search(r'[!@#$%^&*()_+\-=\[\]{};:"\\|,.<>/?]', password):
            complexity_score += 1
        
        if len(password) >= 12 and complexity_score >= 4:
            return "very_strong"
        elif len(password) >= 10 and complexity_score >= 3:
            return "strong"
        elif len(password) >= 8 and complexity_score >= 2:
            return "medium"
        else:
            return "weak"
    
    @staticmethod
    def get_strength_text(strength: str) -> str:
        """
        获取密码强度文本
        
        Args:
            strength: 强度等级
        
        Returns:
            强度文本
        """
        strength_map = {
            "weak": "弱",
            "medium": "中",
            "strong": "强",
            "very_strong": "很强"
        }
        return strength_map.get(strength, "未知")


class ValidationError(Exception):
    """验证错误异常"""
    def __init__(self, message: str):
        self.message = message
        super().__init__(self.message)


def validate_username(username: str) -> str:
    """
    验证用户名（便捷函数）
    
    Args:
        username: 用户名
    
    Returns:
        验证通过的用户名
    
    Raises:
        ValidationError: 验证失败
    """
    is_valid, error_msg = UsernameValidator.validate(username)
    if not is_valid:
        raise ValidationError(error_msg)
    return username


def validate_password(password: str, username: str = None) -> str:
    """
    验证密码（便捷函数）
    
    Args:
        password: 密码
        username: 用户名
    
    Returns:
        验证通过的密码
    
    Raises:
        ValidationError: 验证失败
    """
    is_valid, error_msg = PasswordValidator.validate(password, username)
    if not is_valid:
        raise ValidationError(error_msg)
    return password


def validate_credentials(username: str, password: str) -> Tuple[str, str]:
    """
    验证用户凭证
    
    Args:
        username: 用户名
        password: 密码
    
    Returns:
        (验证通过的用户名，验证通过的密码)
    
    Raises:
        ValidationError: 验证失败
    """
    validated_username = validate_username(username)
    validated_password = validate_password(password, username)
    return validated_username, validated_password
