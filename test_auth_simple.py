"""
登录与注册功能测试脚本
"""
import requests
import sys
import io

# Windows控制台编码处理
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BASE_URL = "http://localhost:8000"
API_BASE = f"{BASE_URL}/api/v1"

class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    RESET = '\033[0m'
    BOLD = '\033[1m'

def print_test(name, passed, detail=""):
    status = f"{Colors.GREEN}[PASS]{Colors.RESET}" if passed else f"{Colors.RED}[FAIL]{Colors.RESET}"
    print(f"  {status} - {name}")
    if detail:
        if passed:
            print(f"         {Colors.GREEN}{detail}{Colors.RESET}")
        else:
            print(f"         {Colors.YELLOW}{detail}{Colors.RESET}")

def test_api_health():
    """测试API服务"""
    print(f"\n{Colors.BOLD}{'='*50}{Colors.RESET}")
    print(f"{Colors.BOLD}API服务健康检查{Colors.RESET}")
    print(f"{Colors.BOLD}{'='*50}{Colors.RESET}")
    try:
        response = requests.get(f"{BASE_URL}/docs", timeout=5)
        print_test("API服务可访问", response.status_code == 200, f"状态码: {response.status_code}")
        return True
    except Exception as e:
        print_test("API服务可访问", False, str(e))
        return False

def test_login_success():
    """测试1: 已有用户登录成功"""
    print(f"\n{Colors.BOLD}{'='*50}{Colors.RESET}")
    print(f"{Colors.BOLD}测试1: 已有用户登录{Colors.RESET}")
    print(f"{Colors.BOLD}{'='*50}{Colors.RESET}")
    try:
        response = requests.post(
            f"{API_BASE}/auth/login",
            json={"username": "testuser", "password": "Test@1234"},
            timeout=5
        )
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                token = data.get('data', {}).get('token', '')
                print_test("testuser登录", True, f"Token: {token[:30]}...")
                return True, token
        print_test("testuser登录", False, f"状态码: {response.status_code}")
        return False, None
    except Exception as e:
        print_test("testuser登录", False, str(e))
        return False, None

def test_login_user_not_exists():
    """测试2: 用户不存在"""
    print(f"\n{Colors.BOLD}{'='*50}{Colors.RESET}")
    print(f"{Colors.BOLD}测试2: 用户不存在场景{Colors.RESET}")
    print(f"{Colors.BOLD}{'='*50}{Colors.RESET}")
    try:
        response = requests.post(
            f"{API_BASE}/auth/login",
            json={"username": "nonexist123456", "password": "Test@1234"},
            timeout=5
        )
        if response.status_code == 401:
            data = response.json()
            # 支持新的响应格式（message字段）和旧格式（detail字段）
            detail = data.get('message', data.get('detail', ''))
            if '未注册' in detail or '不存在' in detail:
                print_test("用户不存在检测", True, detail)
                return True
        print_test("用户不存在检测", False, f"状态码: {response.status_code}, 响应: {response.text[:100]}")
        return False
    except Exception as e:
        print_test("用户不存在检测", False, str(e))
        return False

def test_login_wrong_password():
    """测试3: 密码错误"""
    print(f"\n{Colors.BOLD}{'='*50}{Colors.RESET}")
    print(f"{Colors.BOLD}测试3: 密码错误场景{Colors.RESET}")
    print(f"{Colors.BOLD}{'='*50}{Colors.RESET}")
    try:
        response = requests.post(
            f"{API_BASE}/auth/login",
            json={"username": "testuser", "password": "WrongPassword123"},
            timeout=5
        )
        if response.status_code == 401:
            data = response.json()
            # 支持新的响应格式（message字段）和旧格式（detail字段）
            detail = data.get('message', data.get('detail', ''))
            if '密码错误' in detail or '错误' in detail:
                print_test("密码错误检测", True, detail)
                return True
        print_test("密码错误检测", False, f"状态码: {response.status_code}, 响应: {response.text[:100]}")
        return False
    except Exception as e:
        print_test("密码错误检测", False, str(e))
        return False

def test_register_phone_exists():
    """测试4: 手机号已存在"""
    print(f"\n{Colors.BOLD}{'='*50}{Colors.RESET}")
    print(f"{Colors.BOLD}测试4: 手机号已存在场景{Colors.RESET}")
    print(f"{Colors.BOLD}{'='*50}{Colors.RESET}")
    try:
        response = requests.post(
            f"{API_BASE}/auth/register",
            json={
                "phone": "13800138000",  # 假设这个手机号已存在
                "sms_code": "123456",
                "username": "newtestuser",
                "password": "Test@1234"
            },
            timeout=5
        )
        # 检查返回格式
        if response.status_code == 200:
            data = response.json()
            if data.get('success') == False and data.get('need_login'):
                print_test("手机号已存在检测", True, data.get('message', ''))
                return True
        elif response.status_code == 400:
            data = response.json()
            detail = data.get('detail', '')
            if '手机号' in detail and '已存在' in detail:
                print_test("手机号已存在检测", True, detail)
                return True
        print_test("手机号已存在检测", False, f"状态码: {response.status_code}, 响应: {response.text[:100]}")
        return False
    except Exception as e:
        print_test("手机号已存在检测", False, str(e))
        return False

def test_register_validation():
    """测试5: 注册数据验证"""
    print(f"\n{Colors.BOLD}{'='*50}{Colors.RESET}")
    print(f"{Colors.BOLD}测试5: 注册数据验证{Colors.RESET}")
    print(f"{Colors.BOLD}{'='*50}{Colors.RESET}")
    try:
        # 测试1: 用户名为空
        response1 = requests.post(
            f"{API_BASE}/auth/register",
            json={
                "phone": "13900000001",
                "sms_code": "123456",
                "username": "",
                "password": "Test@1234"
            },
            timeout=5
        )
        passed1 = response1.status_code in [400, 422]
        
        # 测试2: 用户名太短
        response2 = requests.post(
            f"{API_BASE}/auth/register",
            json={
                "phone": "13900000002",
                "sms_code": "123456",
                "username": "ab",
                "password": "Test@1234"
            },
            timeout=5
        )
        passed2 = response2.status_code in [400, 422]
        
        if passed1 and passed2:
            print_test("注册数据验证", True, "空用户名和太短用户名都被拒绝")
            return True
        else:
            print_test("注册数据验证", False, f"空用户名: {passed1}, 太短: {passed2}")
            return False
    except Exception as e:
        print_test("注册数据验证", False, str(e))
        return False

def test_login_validation():
    """测试6: 登录数据验证"""
    print(f"\n{Colors.BOLD}{'='*50}{Colors.RESET}")
    print(f"{Colors.BOLD}测试6: 登录数据验证{Colors.RESET}")
    print(f"{Colors.BOLD}{'='*50}{Colors.RESET}")
    try:
        # 测试1: 空用户名
        response1 = requests.post(
            f"{API_BASE}/auth/login",
            json={"username": "", "password": "Test@1234"},
            timeout=5
        )
        passed1 = response1.status_code in [400, 422]
        
        # 测试2: 空密码
        response2 = requests.post(
            f"{API_BASE}/auth/login",
            json={"username": "testuser", "password": ""},
            timeout=5
        )
        passed2 = response2.status_code in [400, 422]
        
        if passed1 and passed2:
            print_test("登录数据验证", True, "空用户名和空密码都被拒绝")
            return True
        else:
            print_test("登录数据验证", False, f"空用户名: {passed1}, 空密码: {passed2}")
            return False
    except Exception as e:
        print_test("登录数据验证", False, str(e))
        return False

def test_register_new_user():
    """测试7: 新用户注册（模拟）"""
    print(f"\n{Colors.BOLD}{'='*50}{Colors.RESET}")
    print(f"{Colors.BOLD}测试7: 新用户注册（验证流程）{Colors.RESET}")
    print(f"{Colors.BOLD}{'='*50}{Colors.RESET}")
    try:
        import time
        timestamp = int(time.time())
        response = requests.post(
            f"{API_BASE}/auth/register",
            json={
                "phone": f"139{timestamp % 100000000:08d}",
                "sms_code": "123456",
                "username": f"newuser{timestamp}",
                "password": "Test@1234"
            },
            timeout=5
        )
        # 验证码可能会失败，但数据验证应该通过
        if response.status_code == 400:
            data = response.json()
            detail = data.get('detail', '')
            if '验证码' in detail:
                print_test("新用户注册验证", True, "数据验证通过，等待真实验证码")
                return True
            elif '已存在' in detail:
                print_test("新用户注册验证", False, detail)
                return False
        elif response.status_code == 200:
            print_test("新用户注册", True, "注册成功")
            return True
        print_test("新用户注册验证", False, f"状态码: {response.status_code}")
        return False
    except Exception as e:
        print_test("新用户注册验证", False, str(e))
        return False

def main():
    print(f"\n{Colors.BOLD}{Colors.BLUE}{'='*60}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.BLUE}{'登录与注册功能测试'.center(60)}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.BLUE}{'='*60}{Colors.RESET}")
    
    results = []
    
    # 执行测试
    results.append(("API服务健康", test_api_health()))
    results.append(("已有用户登录", test_login_success()[0]))
    results.append(("用户不存在检测", test_login_user_not_exists()))
    results.append(("密码错误检测", test_login_wrong_password()))
    results.append(("手机号已存在检测", test_register_phone_exists()))
    results.append(("注册数据验证", test_register_validation()))
    results.append(("登录数据验证", test_login_validation()))
    results.append(("新用户注册验证", test_register_new_user()))
    
    # 打印总结
    print(f"\n{Colors.BOLD}{'='*60}{Colors.RESET}")
    print(f"{Colors.BOLD}测试总结{Colors.RESET}")
    print(f"{Colors.BOLD}{'='*60}{Colors.RESET}")
    
    passed = sum(1 for _, r in results if r)
    total = len(results)
    
    for name, result in results:
        status = f"{Colors.GREEN}[PASS]{Colors.RESET}" if result else f"{Colors.RED}[FAIL]{Colors.RESET}"
        print(f"  {status} {name}")
    
    print(f"\n{Colors.BOLD}通过: {passed}/{total}{Colors.RESET}")
    
    if passed == total:
        print(f"\n{Colors.GREEN}{Colors.BOLD}[SUCCESS] 所有测试通过!{Colors.RESET}")
    else:
        print(f"\n{Colors.YELLOW}{Colors.BOLD}[WARNING] 部分测试失败{Colors.RESET}")

if __name__ == "__main__":
    main()
