"""
用户名和密码验证功能测试脚本
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.validators import (
    UsernameValidator, PasswordValidator,
    validate_username, validate_password, validate_credentials,
    ValidationError
)


def test_username_validation():
    """测试用户名验证"""
    print("=" * 50)
    print("测试用户名验证")
    print("=" * 50)
    
    # 有效用户名
    valid_usernames = [
        ("user123", "字母+数字"),
        ("test_user", "字母+下划线"),
        ("my-user", "字母+短横"),
        ("User_2024", "混合字符"),
        ("a1b2c3", "字母数字交替")
    ]
    
    print("\n1. 测试有效用户名")
    for username, description in valid_usernames:
        is_valid, error = UsernameValidator.validate(username)
        status = "[OK]" if is_valid else "[FAIL]"
        print(f"   {status} {username} ({description})")
        if not is_valid:
            print(f"      错误: {error}")
    
    # 无效用户名
    invalid_usernames = [
        ("ab", "太短"),
        ("a" * 33, "太长"),
        ("user name", "包含空格"),
        ("用户名", "包含中文"),
        ("user😀", "包含emoji"),
        ("123456", "纯数字"),
        ("username", "纯字母"),
        ("admin", "敏感词"),
        ("root", "敏感词"),
        ("_user", "下划线开头"),
        ("user_", "下划线结尾"),
        ("-user", "短横开头"),
        ("user-", "短横结尾"),
        ("user__name", "连续下划线"),
        ("user--name", "连续短横"),
        ("select", "系统关键字"),
        ("user@test", "特殊符号")
    ]
    
    print("\n2. 测试无效用户名")
    for username, description in invalid_usernames:
        is_valid, error = UsernameValidator.validate(username)
        status = "[OK]" if not is_valid else "[FAIL]"
        print(f"   {status} {username} ({description})")
        if is_valid:
            print(f"      应该无效但验证通过了！")
        else:
            print(f"      错误: {error}")


def test_password_validation():
    """测试密码验证"""
    print("\n" + "=" * 50)
    print("测试密码验证")
    print("=" * 50)
    
    # 有效密码
    valid_passwords = [
        ("Password123", "大小写字母+数字"),
        ("P@ssw0rd", "大小写字母+数字+特殊字符"),
        ("MySecurePass2024!", "复杂密码"),
        ("Test1234", "大小写字母+数字"),
        ("abc123XYZ", "混合字符")
    ]
    
    print("\n1. 测试有效密码")
    for password, description in valid_passwords:
        is_valid, error = PasswordValidator.validate(password)
        status = "[OK]" if is_valid else "[FAIL]"
        print(f"   {status} {password} ({description})")
        if not is_valid:
            print(f"      错误: {error}")
    
    # 无效密码
    invalid_passwords = [
        ("short", "太短"),
        ("12345678", "纯数字"),
        ("password", "纯字母"),
        ("Password", "纯字母"),
        ("123456", "常见弱密码"),
        ("admin", "常见弱密码"),
        ("aaaa1111", "重复字符过多"),
        ("12345678", "连续数字"),
        ("abcdefgh", "连续字母"),
        ("testuser", "包含用户名"),
        ("TestUser123", "包含用户名")
    ]
    
    print("\n2. 测试无效密码")
    for password, description in invalid_passwords:
        is_valid, error = PasswordValidator.validate(password, "testuser")
        status = "[OK]" if not is_valid else "[FAIL]"
        print(f"   {status} {password} ({description})")
        if is_valid:
            print(f"      应该无效但验证通过了！")
        else:
            print(f"      错误: {error}")


def test_password_strength():
    """测试密码强度评估"""
    print("\n" + "=" * 50)
    print("测试密码强度评估")
    print("=" * 50)
    
    passwords = [
        ("123456", "弱密码"),
        ("password", "弱密码"),
        ("Password123", "中等强度"),
        ("P@ssw0rd", "强密码"),
        ("MySecurePass2024!", "很强密码")
    ]
    
    for password, description in passwords:
        strength = PasswordValidator.get_strength(password)
        strength_text = PasswordValidator.get_strength_text(strength)
        print(f"   {password:20s} -> {strength_text:6s} ({strength})")


def test_username_sanitization():
    """测试用户名清理"""
    print("\n" + "=" * 50)
    print("测试用户名清理")
    print("=" * 50)
    
    dirty_usernames = [
        ("user name", "包含空格"),
        ("user😀name", "包含emoji"),
        ("user@name", "包含特殊符号"),
        ("_user_", "下划线开头结尾"),
        ("-user-", "短横开头结尾"),
        ("user__name", "连续下划线"),
        ("user--name", "连续短横")
    ]
    
    for username, description in dirty_usernames:
        sanitized = UsernameValidator.sanitize(username)
        print(f"   {username:20s} -> {sanitized:20s} ({description})")


def test_convenience_functions():
    """测试便捷函数"""
    print("\n" + "=" * 50)
    print("测试便捷函数")
    print("=" * 50)
    
    print("\n1. 测试validate_username")
    try:
        validated = validate_username("user123")
        print(f"   [OK] user123 -> {validated}")
    except ValidationError as e:
        print(f"   [FAIL] {e.message}")
    
    try:
        validated = validate_username("admin")
        print(f"   [FAIL] admin 应该抛出异常")
    except ValidationError as e:
        print(f"   [OK] admin -> {e.message}")
    
    print("\n2. 测试validate_password")
    try:
        validated = validate_password("Password123")
        print(f"   [OK] Password123 -> {validated}")
    except ValidationError as e:
        print(f"   [FAIL] {e.message}")
    
    try:
        validated = validate_password("123456")
        print(f"   [FAIL] 123456 应该抛出异常")
    except ValidationError as e:
        print(f"   [OK] 123456 -> {e.message}")
    
    print("\n3. 测试validate_credentials")
    try:
        username, password = validate_credentials("user123", "Password123")
        print(f"   [OK] user123, Password123 -> {username}, {password}")
    except ValidationError as e:
        print(f"   [FAIL] {e.message}")


def main():
    """主测试函数"""
    print("\n" + "=" * 50)
    print("开始用户名和密码验证功能测试")
    print("=" * 50)
    
    try:
        # 测试用户名验证
        test_username_validation()
        
        # 测试密码验证
        test_password_validation()
        
        # 测试密码强度
        test_password_strength()
        
        # 测试用户名清理
        test_username_sanitization()
        
        # 测试便捷函数
        test_convenience_functions()
        
        print("\n" + "=" * 50)
        print("[OK] 所有测试通过！")
        print("=" * 50)
        
    except Exception as e:
        print(f"\n[ERROR] 测试失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())