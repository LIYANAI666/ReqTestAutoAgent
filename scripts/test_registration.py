"""
测试用户注册验证规则
"""
# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from utils.validators import UsernameValidator, PasswordValidator

def test_username_validation():
    """测试用户名验证"""
    print("=" * 60)
    print("用户名验证测试")
    print("=" * 60)
    
    # 有效用户名
    valid_usernames = [
        "user01",
        "test_user",
        "test-user",
        "User123",
        "abc1234",
        "test_01",
        "user-01-test"
    ]
    
    print("\n[PASS] 应该通过的用户名：")
    for username in valid_usernames:
        is_valid, error = UsernameValidator.validate(username)
        status = "[OK]" if is_valid else "[FAIL]"
        print(f"  {status} {username}: {error if not is_valid else '通过'}")
    
    # 无效用户名
    invalid_usernames = [
        ("admin", "敏感词"),
        ("root", "敏感词"),
        ("test", "敏感词"),
        ("user", "敏感词"),
        ("abc", "长度不足"),
        ("a", "长度不足"),
        ("12345", "纯数字"),
        ("abcdef", "纯字母"),
        ("user name", "包含空格"),
        ("用户 01", "包含中文"),
        ("user@01", "特殊符号"),
        ("_user01", "下划线开头"),
        ("-user01", "短横开头"),
        ("user01_", "下划线结尾"),
        ("user01-", "短横结尾"),
        ("user__01", "连续下划线"),
        ("user--01", "连续短横"),
        ("select", "系统关键字"),
        ("drop", "系统关键字"),
    ]
    
    print("\n[FAIL] 应该失败的用户名：")
    for username, reason in invalid_usernames:
        is_valid, error = UsernameValidator.validate(username)
        status = "[OK]" if not is_valid else "[FAIL]"
        print(f"  {status} {username} ({reason}): {error if not is_valid else '应该失败'}")


def test_password_validation():
    """测试密码验证"""
    print("\n" + "=" * 60)
    print("密码验证测试")
    print("=" * 60)
    
    # 有效密码
    valid_passwords = [
        "Pass123!",
        "Test@2024",
        "MyP@ssw0rd",
        "Secure#123",
        "Abcd1234",
    ]
    
    print("\n[PASS] 应该通过的密码：")
    for password in valid_passwords:
        is_valid, error = PasswordValidator.validate(password)
        status = "[OK]" if is_valid else "[FAIL]"
        strength = PasswordValidator.get_strength(password)
        strength_text = PasswordValidator.get_strength_text(strength)
        print(f"  {status} {password}: {error if not is_valid else f'通过 (强度：{strength_text})'}")
    
    # 无效密码
    invalid_passwords = [
        ("123456", "长度不足"),
        ("1234567", "长度不足"),
        ("password", "弱密码"),
        ("12345678", "弱密码"),
        ("qwerty", "弱密码"),
        ("abc123", "弱密码"),
        ("abcd", "长度不足"),
        ("Abcd", "长度不足"),
        ("12345678", "纯数字"),
        ("abcdefgh", "纯字母"),
        ("user01Pass", "包含用户名"),
        ("Passuser01", "包含用户名"),
    ]
    
    print("\n[FAIL] 应该失败的密码：")
    for password, reason in invalid_passwords:
        is_valid, error = PasswordValidator.validate(password, username="user01")
        status = "[OK]" if not is_valid else "[FAIL]"
        print(f"  {status} {password} ({reason}): {error if not is_valid else '应该失败'}")


if __name__ == "__main__":
    test_username_validation()
    test_password_validation()
    
    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)
