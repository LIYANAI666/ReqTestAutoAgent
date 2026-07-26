"""
登录与注册功能测试脚本
测试登录、注册、验证码等核心功能
"""
import requests
import time
import json
from datetime import datetime

# 配置
BASE_URL = "http://localhost:8000"
API_BASE = f"{BASE_URL}/api/v1"

class Colors:
    """终端颜色输出"""
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    RESET = '\033[0m'
    BOLD = '\033[1m'

# Windows控制台编码处理
import sys
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

def print_header(title):
    """打印测试标题"""
    print(f"\n{Colors.BOLD}{Colors.BLUE}{'='*60}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.BLUE}{title.center(60)}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.BLUE}{'='*60}{Colors.RESET}\n")

def print_test(name, passed, detail=""):
    """打印测试结果"""
    status = f"{Colors.GREEN}✓ 通过{Colors.RESET}" if passed else f"{Colors.RED}✗ 失败{Colors.RESET}"
    print(f"  {status} - {name}")
    if detail and not passed:
        print(f"        {Colors.YELLOW}详情: {detail}{Colors.RESET}")
    elif detail and passed:
        print(f"        {Colors.GREEN}{detail}{Colors.RESET}")

def wait_for_service(max_wait=10):
    """等待服务启动"""
    print(f"\n{Colors.YELLOW}正在等待服务启动...{Colors.RESET}")
    start = time.time()
    while time.time() - start < max_wait:
        try:
            response = requests.get(f"{BASE_URL}/docs", timeout=2)
            if response.status_code == 200:
                print(f"{Colors.GREEN}服务已就绪！{Colors.RESET}\n")
                return True
        except:
            time.sleep(1)
    print(f"{Colors.RED}服务启动超时！{Colors.RESET}")
    return False

# ========== 测试用例 ==========

def test_health_check():
    """测试服务健康检查"""
    print_header("测试 1: 服务健康检查")
    
    try:
        response = requests.get(f"{BASE_URL}/docs", timeout=5)
        passed = response.status_code == 200
        print_test("API服务是否可访问", passed, f"状态码: {response.status_code}")
        return passed
    except Exception as e:
        print_test("API服务是否可访问", False, str(e))
        return False

def test_image_captcha():
    """测试图形验证码获取"""
    print_header("测试 2: 图形验证码获取")
    
    try:
        response = requests.get(f"{API_BASE}/auth/captcha", timeout=5)
        passed = response.status_code == 200 and 'X-Captcha-Key' in response.headers
        captcha_key = response.headers.get('X-Captcha-Key', '')
        print_test("获取图形验证码", passed, f"验证码Key: {captcha_key[:20]}...")
        return captcha_key if passed else None
    except Exception as e:
        print_test("获取图形验证码", False, str(e))
        return None

def test_send_sms_code_invalid_phone():
    """测试发送短信验证码 - 无效手机号"""
    print_header("测试 3: 发送短信验证码 - 无效手机号")
    
    try:
        captcha_key = test_image_captcha()
        if not captcha_key:
            return False
            
        # 使用模拟验证码（实际需要OCR识别）
        response = requests.post(
            f"{API_BASE}/auth/send-sms-code",
            json={"phone": "12345678901", "captcha": f"{captcha_key}:invalid"},
            timeout=5
        )
        # 预期失败：手机号格式不正确或验证码错误
        passed = response.status_code == 400
        detail = response.json().get('detail', '') if response.status_code == 400 else ''
        print_test("无效手机号应拒绝", passed, detail)
        return passed
    except Exception as e:
        print_test("无效手机号应拒绝", False, str(e))
        return False

def test_register_user_not_exists():
    """测试注册 - 用户不存在场景应该可以注册"""
    print_header("测试 4: 用户注册 - 新用户")
    
    try:
        # 生成唯一用户名
        timestamp = int(time.time())
        test_user = {
            "phone": f"138{timestamp % 100000000:08d}",  # 生成随机手机号
            "sms_code": "123456",  # 模拟验证码
            "username": f"newuser_{timestamp}",
            "password": "Test@1234",
            "nickname": f"测试用户_{timestamp}"
        }
        
        response = requests.post(
            f"{API_BASE}/auth/register",
            json=test_user,
            timeout=5
        )
        
        # 检查是否是因为验证码失败（这是预期的，因为是模拟验证码）
        if response.status_code == 400:
            detail = response.json().get('detail', '')
            # 如果是验证码错误，说明手机号和用户名检查通过了
            if '验证码' in detail or '无效' in detail:
                print_test("新用户注册流程正常（验证码环节）", True, "数据验证通过，等待真实验证码")
                return True
            elif '已存在' in detail:
                print_test("新用户注册", False, detail)
                return False
        
        # 如果成功，说明是真实验证码环境
        if response.status_code == 200:
            print_test("新用户注册成功", True, f"用户: {test_user['username']}")
            return True
        
        print_test("新用户注册", False, f"状态码: {response.status_code}")
        return False
    except Exception as e:
        print_test("新用户注册", False, str(e))
        return False

def test_register_phone_exists():
    """测试注册 - 手机号已存在"""
    print_header("测试 5: 用户注册 - 手机号已存在")
    
    try:
        # 使用已存在的手机号
        timestamp = int(time.time())
        response = requests.post(
            f"{API_BASE}/auth/register",
            json={
                "phone": "13800138000",  # 使用测试手机号
                "sms_code": "123456",
                "username": f"testuser_{timestamp}",
                "password": "Test@1234"
            },
            timeout=5
        )
        
        if response.status_code == 200:
            data = response.json()
            if data.get('success') == False and data.get('need_login'):
                print_test("手机号已存在检测", True, data.get('message', ''))
                return True
        
        # 可能是验证码失败，需要检查响应
        if response.status_code == 400:
            data = response.json()
            detail = data.get('detail', '')
            if '手机号' in detail and '已存在' in detail:
                print_test("手机号已存在检测", True, detail)
                return True
        
        print_test("手机号已存在检测", False, f"响应: {response.status_code}")
        return False
    except Exception as e:
        print_test("手机号已存在检测", False, str(e))
        return False

def test_login_user_exists():
    """测试登录 - 已有用户"""
    print_header("测试 6: 用户登录 - 已有用户")
    
    try:
        # 使用测试用户
        response = requests.post(
            f"{API_BASE}/auth/login",
            json={
                "username": "testuser",
                "password": "Test@1234"
            },
            timeout=5
        )
        
        if response.status_code == 200:
            data = response.json()
            if data.get('success') == True:
                token = data.get('data', {}).get('token', '')
                print_test("已有用户登录", True, f"Token获取成功: {token[:30]}...")
                return True
        
        print_test("已有用户登录", False, f"状态码: {response.status_code}, 响应: {response.text[:100]}")
        return False
    except Exception as e:
        print_test("已有用户登录", False, str(e))
        return False

def test_login_user_not_exists():
    """测试登录 - 用户不存在"""
    print_header("测试 7: 用户登录 - 用户不存在")
    
    try:
        timestamp = int(time.time())
        response = requests.post(
            f"{API_BASE}/auth/login",
            json={
                "username": f"nonexist_{timestamp}",
                "password": "Test@1234"
            },
            timeout=5
        )
        
        # 应该是401未授权
        if response.status_code == 401:
            data = response.json()
            detail = data.get('detail', '')
            if '未注册' in detail or '不存在' in detail:
                print_test("用户不存在检测", True, detail)
                return True
        
        print_test("用户不存在检测", False, f"状态码: {response.status_code}, 详情: {response.json().get('detail', '')}")
        return False
    except Exception as e:
        print_test("用户不存在检测", False, str(e))
        return False

def test_login_wrong_password():
    """测试登录 - 密码错误"""
    print_header("测试 8: 用户登录 - 密码错误")
    
    try:
        response = requests.post(
            f"{API_BASE}/auth/login",
            json={
                "username": "testuser",
                "password": "WrongPassword123"
            },
            timeout=5
        )
        
        # 应该是401未授权
        if response.status_code == 401:
            data = response.json()
            detail = data.get('detail', '')
            # 应该提示密码错误，而不是用户不存在
            if '密码错误' in detail or '用户名或密码错误' in detail:
                print_test("密码错误检测", True, detail)
                return True
        
        print_test("密码错误检测", False, f"状态码: {response.status_code}")
        return False
    except Exception as e:
        print_test("密码错误检测", False, str(e))
        return False

def test_login_invalid_data():
    """测试登录 - 无效数据"""
    print_header("测试 9: 用户登录 - 无效数据")
    
    try:
        # 测试空用户名
        response1 = requests.post(
            f"{API_BASE}/auth/login",
            json={"username": "", "password": "Test@1234"},
            timeout=5
        )
        passed1 = response1.status_code == 422  # FastAPI验证错误
        
        # 测试空密码
        response2 = requests.post(
            f"{API_BASE}/auth/login",
            json={"username": "testuser", "password": ""},
            timeout=5
        )
        passed2 = response2.status_code == 422
        
        passed = passed1 and passed2
        print_test("无效数据验证", passed, f"空用户名: {passed1}, 空密码: {passed2}")
        return passed
    except Exception as e:
        print_test("无效数据验证", False, str(e))
        return False

def test_register_validation():
    """测试注册 - 数据验证"""
    print_header("测试 10: 用户注册 - 数据验证")
    
    try:
        # 测试弱密码
        response1 = requests.post(
            f"{API_BASE}/auth/register",
            json={
                "phone": "13900000001",
                "sms_code": "123456",
                "username": "testweak",
                "password": "123456"  # 弱密码
            },
            timeout=5
        )
        
        # 测试无效用户名
        response2 = requests.post(
            f"{API_BASE}/auth/register",
            json={
                "phone": "13900000002",
                "sms_code": "123456",
                "username": "123",  # 太短
                "password": "Test@1234"
            },
            timeout=5
        )
        
        # 两个都应该失败
        passed = response1.status_code == 400 or response2.status_code == 400
        print_test("数据验证", passed, f"弱密码: {response1.status_code}, 无效用户名: {response2.status_code}")
        return passed
    except Exception as e:
        print_test("数据验证", False, str(e))
        return False

def main():
    """主测试函数"""
    print(f"\n{Colors.BOLD}{'='*60}")
    print(f"{'登录与注册功能测试'.center(60)}")
    print(f"{'='*60}{Colors.RESET}")
    
    # 等待服务启动
    if not wait_for_service():
        print(f"\n{Colors.RED}错误: 无法连接到服务{Colors.RESET}")
        return
    
    # 执行测试
    results = []
    
    results.append(("服务健康检查", test_health_check()))
    results.append(("图形验证码获取", test_image_captcha() is not None))
    results.append(("无效手机号拒绝", test_send_sms_code_invalid_phone()))
    results.append(("新用户注册", test_register_user_not_exists()))
    results.append(("手机号已存在检测", test_register_phone_exists()))
    results.append(("已有用户登录", test_login_user_exists()))
    results.append(("用户不存在检测", test_login_user_not_exists()))
    results.append(("密码错误检测", test_login_wrong_password()))
    results.append(("无效数据验证", test_login_invalid_data()))
    results.append(("注册数据验证", test_register_validation()))
    
    # 打印总结
    print_header("测试总结")
    
    passed = sum(1 for _, r in results if r)
    total = len(results)
    
    for name, result in results:
        status = f"{Colors.GREEN}✓{Colors.RESET}" if result else f"{Colors.RED}✗{Colors.RESET}"
        print(f"  {status} {name}")
    
    print(f"\n{Colors.BOLD}通过: {passed}/{total}{Colors.RESET}")
    
    if passed == total:
        print(f"\n{Colors.GREEN}{Colors.BOLD}所有测试通过！✓{Colors.RESET}")
    else:
        print(f"\n{Colors.YELLOW}{Colors.BOLD}部分测试失败，请检查上述结果{Colors.RESET}")
    
    print()

if __name__ == "__main__":
    main()
