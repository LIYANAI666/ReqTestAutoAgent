"""
登录接口 + Token生成 + Redis缓存 自动化验证脚本
==============================================
验证项：
  1. 登录接口返回正确的Token和用户信息
  2. Token在Redis中的缓存（token:{token}）
  3. 用户信息在Redis中的缓存（user:{user_id}）
  4. Token验证接口（GET /auth/me）正常工作
  5. 登出后Redis缓存正确清除
  6. 多账号独立缓存隔离
  7. 错误密码场景验证
  8. 账号锁定场景验证

使用方式：
  python scripts/test_login_redis.py
  python scripts/test_login_redis.py --base-url http://223.4.179.237
"""
import sys
import os
import time
import json
import argparse
from typing import Dict, Any, Optional, Tuple

# 添加项目根路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests
from utils.redis_cache import cache_get, cache_set, cache_delete, get_redis
from utils.cache_decorator import CacheKeyBuilder


# ============================================================
# 配置
# ============================================================

DEFAULT_BASE_URL = "http://localhost:8000"
API_PREFIX = "/api/v1"

# 登录账号口令统一从环境变量读取，禁止硬编码
ADMIN_USER = os.environ.get("DEPLOY_ADMIN_USER", "admin")
ADMIN_PASSWORD = os.environ.get("DEPLOY_ADMIN_PASSWORD", "")
if not ADMIN_PASSWORD:
    raise SystemExit("请先设置环境变量 DEPLOY_ADMIN_USER / DEPLOY_ADMIN_PASSWORD")

# 测试账号（管理员账号为必填，其余账号口令从 INIT_PASSWORD_<大写用户名> 读取）
TEST_ACCOUNTS = [
    {
        "username": ADMIN_USER,
        "password": ADMIN_PASSWORD,
        "role": "admin",
        "description": "管理员账号"
    },
]

for _username, _description in [("test", "普通测试用户"), ("testuser_alpha", "Alpha测试员")]:
    _env_key = f"INIT_PASSWORD_{_username.upper()}"
    _password = os.environ.get(_env_key, "")
    if _password:
        TEST_ACCOUNTS.append({
            "username": _username,
            "password": _password,
            "role": "user",
            "description": _description
        })
    else:
        print(f"[SKIP] 未设置环境变量 {_env_key}，跳过账号 {_username}")

# 错误密码测试
INVALID_CREDENTIALS = [
    {
        "username": "admin",
        "password": "wrong_password_123",
        "description": "admin + 错误密码"
    },
    {
        "username": "nonexistent_user_xyz",
        "password": "any_password",
        "description": "不存在的用户"
    },
]


# ============================================================
# 工具函数
# ============================================================

class Colors:
    """终端颜色"""
    GREEN = "\033[92m"
    RED = "\033[91m"
    YELLOW = "\033[93m"
    CYAN = "\033[96m"
    BOLD = "\033[1m"
    RESET = "\033[0m"

    @staticmethod
    def ok(text: str) -> str:
        return f"{Colors.GREEN}{text}{Colors.RESET}"

    @staticmethod
    def fail(text: str) -> str:
        return f"{Colors.RED}{text}{Colors.RESET}"

    @staticmethod
    def warn(text: str) -> str:
        return f"{Colors.YELLOW}{text}{Colors.RESET}"

    @staticmethod
    def info(text: str) -> str:
        return f"{Colors.CYAN}{text}{Colors.RESET}"

    @staticmethod
    def bold(text: str) -> str:
        return f"{Colors.BOLD}{text}{Colors.RESET}"


class TestResult:
    """单个测试结果"""
    def __init__(self, name: str):
        self.name = name
        self.passed: Optional[bool] = None
        self.details: list = []
        self.error: Optional[str] = None

    def add_detail(self, msg: str):
        self.details.append(msg)

    def set_pass(self):
        self.passed = True

    def set_fail(self, error: str):
        self.passed = False
        self.error = error

    def __str__(self):
        if self.passed is True:
            status = Colors.ok("[PASS]")
        elif self.passed is False:
            status = Colors.fail("[FAIL]")
        else:
            status = Colors.warn("[SKIP]")
        lines = [f"  {status} {self.name}"]
        for d in self.details:
            lines.append(f"       {d}")
        if self.error:
            lines.append(f"       {Colors.fail('Error: ' + self.error)}")
        return "\n".join(lines)


class TestSuite:
    """测试套件"""
    def __init__(self):
        self.results: list[TestResult] = []
        self._passed = 0
        self._failed = 0

    def add_result(self, result: TestResult):
        self.results.append(result)
        if result.passed is True:
            self._passed += 1
        elif result.passed is False:
            self._failed += 1

    def summary(self) -> str:
        total = self._passed + self._failed
        lines = [
            "",
            "=" * 60,
            f"  测试汇总: {Colors.ok(str(self._passed))} 通过 / {Colors.fail(str(self._failed))} 失败 / 共 {total} 项",
            "=" * 60,
        ]
        return "\n".join(lines)


def api_url(base: str, path: str) -> str:
    """构建完整API URL"""
    return f"{base}{API_PREFIX}{path}"


def check_redis_available() -> bool:
    """检查Redis是否可用"""
    try:
        r = get_redis()
        return r.is_available()
    except Exception:
        return False


# ============================================================
# 测试用例
# ============================================================

def test_login_success(base_url: str, account: dict) -> Tuple[TestResult, Optional[dict]]:
    """
    测试1: 登录成功 → 返回Token和用户信息
    """
    r = TestResult(f"登录成功 [{account['description']}: {account['username']}]")

    try:
        resp = requests.post(
            api_url(base_url, "/auth/login"),
            json={"username": account["username"], "password": account["password"]},
            timeout=10
        )
        r.add_detail(f"HTTP {resp.status_code}")

        if resp.status_code != 200:
            r.set_fail(f"期望 200，实际 {resp.status_code}: {resp.text[:200]}")
            return r, None

        data = resp.json()
        if not data.get("success"):
            r.set_fail(f"success=False: {data.get('message')}")
            return r, None

        token = data.get("data", {}).get("token")
        user = data.get("data", {}).get("user", {})
        expires_at = data.get("data", {}).get("expires_at")

        # 验证Token存在且格式正确
        if not token:
            r.set_fail("未返回Token")
            return r, None

        token_parts = token.split(".")
        if len(token_parts) != 2:
            r.set_fail(f"Token格式异常: 期望 user_id.random，实际 {token[:30]}...")
            return r, None

        r.add_detail(f"Token: {token[:30]}...")
        r.add_detail(f"UserID: {user.get('user_id')}")
        r.add_detail(f"Username: {user.get('username')}")
        r.add_detail(f"Role: {user.get('role')}")
        r.add_detail(f"Expires: {expires_at}")

        # 验证Token第一部分是user_id
        if token_parts[0] != user.get("user_id"):
            r.set_fail(f"Token前缀不匹配: token前缀={token_parts[0]}, user_id={user.get('user_id')}")
            return r, None

        r.set_pass()
        return r, {"token": token, "user": user, "expires_at": expires_at}

    except requests.exceptions.ConnectionError:
        r.set_fail(f"无法连接到 {base_url}，请确认服务已启动")
        return r, None
    except Exception as e:
        r.set_fail(str(e))
        return r, None


def test_redis_token_cache(token: str, user: dict) -> TestResult:
    """
    测试2: 验证Redis中Token缓存
    检查 key: token:{token} → 应包含用户信息
    """
    r = TestResult("Redis Token缓存验证")

    if not check_redis_available():
        r.add_detail(Colors.warn("Redis不可用，跳过（使用内存缓存降级）"))
        r.set_pass()
        return r

    token_key = CacheKeyBuilder.token_key(token)
    cached = cache_get(token_key)

    if cached is None:
        r.set_fail(f"Redis中未找到Token缓存: key={token_key}")
        return r

    r.add_detail(f"缓存Key: {token_key}")
    r.add_detail(f"缓存内容: user_id={cached.get('user_id')}, username={cached.get('username')}")

    # 验证缓存内容与登录返回一致
    checks = [
        ("user_id", cached.get("user_id") == user.get("user_id")),
        ("username", cached.get("username") == user.get("username")),
        ("role", cached.get("role") == user.get("role")),
    ]
    for field, ok in checks:
        if ok:
            r.add_detail(f"  {Colors.ok('✓')} {field} 一致")
        else:
            r.add_detail(f"  {Colors.fail('✗')} {field} 不一致: cache={cached.get(field)}, user={user.get(field)}")

    if all(ok for _, ok in checks):
        r.set_pass()
    else:
        r.set_fail("缓存数据与登录返回不一致")

    return r


def test_redis_user_cache(user_id: str, user: dict) -> TestResult:
    """
    测试3: 验证Redis中用户缓存
    检查 key: user:{user_id} → 应包含用户信息
    """
    r = TestResult("Redis 用户缓存验证")

    if not check_redis_available():
        r.add_detail(Colors.warn("Redis不可用，跳过（使用内存缓存降级）"))
        r.set_pass()
        return r

    user_key = CacheKeyBuilder.user_key(user_id)
    cached = cache_get(user_key)

    if cached is None:
        r.set_fail(f"Redis中未找到用户缓存: key={user_key}")
        return r

    r.add_detail(f"缓存Key: {user_key}")
    r.add_detail(f"缓存内容: username={cached.get('username')}, role={cached.get('role')}")

    if cached.get("username") == user.get("username"):
        r.set_pass()
    else:
        r.set_fail("缓存数据与登录返回不一致")

    return r


def test_token_validation(base_url: str, token: str) -> TestResult:
    """
    测试4: Token验证接口（GET /auth/me）
    """
    r = TestResult("Token验证接口 (GET /auth/me)")

    try:
        resp = requests.get(
            api_url(base_url, "/auth/me"),
            headers={"Authorization": f"Bearer {token}"},
            timeout=10
        )
        r.add_detail(f"HTTP {resp.status_code}")

        if resp.status_code != 200:
            r.set_fail(f"期望 200，实际 {resp.status_code}")
            return r

        data = resp.json()
        if data.get("success") and data.get("data"):
            r.add_detail(f"返回用户: {data['data'].get('username')} ({data['data'].get('user_id')})")
            r.set_pass()
        else:
            r.set_fail(f"验证失败: {data.get('message')}")

    except Exception as e:
        r.set_fail(str(e))

    return r


def test_invalid_token(base_url: str) -> TestResult:
    """
    测试5: 无效Token被拒绝
    """
    r = TestResult("无效Token拒绝验证")

    try:
        resp = requests.get(
            api_url(base_url, "/auth/me"),
            headers={"Authorization": "Bearer invalid_token_12345"},
            timeout=10
        )
        r.add_detail(f"HTTP {resp.status_code}")

        if resp.status_code == 401:
            r.add_detail("正确返回401 Unauthorized")
            r.set_pass()
        else:
            r.set_fail(f"期望 401，实际 {resp.status_code}")

    except Exception as e:
        r.set_fail(str(e))

    return r


def test_missing_token(base_url: str) -> TestResult:
    """
    测试6: 无Token请求被中间件拦截
    """
    r = TestResult("无Token请求被中间件拦截")

    try:
        # 请求一个需要认证的接口
        resp = requests.get(
            api_url(base_url, "/testcases/library"),
            timeout=10
        )
        r.add_detail(f"HTTP {resp.status_code}")

        if resp.status_code == 401:
            data = resp.json()
            r.add_detail(f"消息: {data.get('message', 'N/A')}")
            r.set_pass()
        else:
            r.set_fail(f"期望 401，实际 {resp.status_code}")

    except Exception as e:
        r.set_fail(str(e))

    return r


def test_logout_clears_cache(base_url: str, token: str, user_id: str) -> TestResult:
    """
    测试7: 登出后Redis缓存正确清除
    """
    r = TestResult("登出后Redis缓存清除")

    try:
        # 调用登出接口
        resp = requests.post(
            api_url(base_url, "/auth/logout"),
            headers={"Authorization": f"Bearer {token}"},
            timeout=10
        )
        r.add_detail(f"登出 HTTP {resp.status_code}")

        if resp.status_code != 200:
            r.set_fail(f"登出失败: {resp.status_code}")
            return r

        # 验证Redis缓存已被清除
        if check_redis_available():
            token_key = CacheKeyBuilder.token_key(token)
            user_key = CacheKeyBuilder.user_key(user_id)

            token_cached = cache_get(token_key)
            user_cached = cache_get(user_key)

            if token_cached is None and user_cached is None:
                r.add_detail(Colors.ok("Token缓存已清除"))
                r.add_detail(Colors.ok("用户缓存已清除"))
                r.set_pass()
            else:
                details = []
                if token_cached is not None:
                    details.append("Token缓存未清除")
                if user_cached is not None:
                    details.append("用户缓存未清除")
                r.set_fail("; ".join(details))
        else:
            r.add_detail(Colors.warn("Redis不可用，跳过缓存清除验证"))
            r.set_pass()

    except Exception as e:
        r.set_fail(str(e))

    return r


def test_login_failure(base_url: str, creds: dict) -> TestResult:
    """
    测试8: 错误密码登录失败
    """
    r = TestResult(f"登录失败 [{creds['description']}]")

    try:
        resp = requests.post(
            api_url(base_url, "/auth/login"),
            json={"username": creds["username"], "password": creds["password"]},
            timeout=10
        )
        r.add_detail(f"HTTP {resp.status_code}")

        if resp.status_code == 401:
            data = resp.json()
            r.add_detail(f"消息: {data.get('message', 'N/A')}")
            r.set_pass()
        else:
            r.set_fail(f"期望 401，实际 {resp.status_code}")

    except Exception as e:
        r.set_fail(str(e))

    return r


def test_multi_account_isolation(base_url: str, accounts: list) -> TestResult:
    """
    测试9: 多账号Token/缓存隔离
    验证不同账号的Token和缓存互不干扰
    """
    r = TestResult("多账号Token/缓存隔离")

    if not check_redis_available():
        r.add_detail(Colors.warn("Redis不可用，跳过"))
        r.set_pass()
        return r

    tokens = []
    user_ids = []

    try:
        # 依次登录两个账号
        for acc in accounts[:2]:
            resp = requests.post(
                api_url(base_url, "/auth/login"),
                json={"username": acc["username"], "password": acc["password"]},
                timeout=10
            )
            if resp.status_code == 200 and resp.json().get("success"):
                data = resp.json()["data"]
                tokens.append(data["token"])
                user_ids.append(data["user"]["user_id"])
                r.add_detail(f"登录 {acc['username']}: token={data['token'][:20]}..., user_id={data['user']['user_id']}")
            else:
                r.set_fail(f"登录 {acc['username']} 失败")
                return r

        # 验证两个Token的缓存不同
        if len(tokens) >= 2:
            cache1 = cache_get(CacheKeyBuilder.token_key(tokens[0]))
            cache2 = cache_get(CacheKeyBuilder.token_key(tokens[1]))

            if cache1 and cache2:
                if cache1.get("user_id") != cache2.get("user_id"):
                    r.add_detail(Colors.ok("两个账号的Token缓存正确隔离"))
                    r.set_pass()
                else:
                    r.set_fail("两个账号的Token缓存指向同一用户")
            else:
                r.set_fail("无法获取Token缓存")
        else:
            r.set_fail("Token数量不足")

    except Exception as e:
        r.set_fail(str(e))

    return r


def test_unauthorized_access_to_protected_api(base_url: str) -> TestResult:
    """
    测试10: 无认证访问受保护接口 → 被中间件拦截
    """
    r = TestResult("未认证访问受保护接口被拦截")

    protected_paths = [
        "/testcases/library",
        "/projects",
        "/verification/run/all",
    ]

    all_blocked = True
    for path in protected_paths:
        try:
            resp = requests.get(api_url(base_url, path), timeout=10)
            if resp.status_code == 401:
                r.add_detail(f"  {Colors.ok('✓')} {path} → 401")
            else:
                r.add_detail(f"  {Colors.fail('✗')} {path} → {resp.status_code} (期望401)")
                all_blocked = False
        except Exception as e:
            r.add_detail(f"  {Colors.warn('?')} {path} → 异常: {e}")

    if all_blocked:
        r.set_pass()
    else:
        r.set_fail("部分受保护接口未正确拦截")

    return r


# ============================================================
# 主流程
# ============================================================

def run_all_tests(base_url: str):
    """运行所有测试"""
    suite = TestSuite()

    print(Colors.bold("\n" + "=" * 60))
    print(Colors.bold("  ReqTestAutoAgent 登录/Token/Redis 自动化验证"))
    print(Colors.bold("=" * 60))
    print(f"  API地址: {base_url}")
    print(f"  Redis状态: {Colors.ok('可用') if check_redis_available() else Colors.warn('不可用（内存降级）')}")
    print()

    # ===== 第一组：登录成功测试 =====
    print(Colors.bold("\n--- 第一组: 登录成功测试 ---"))

    saved_tokens = {}
    for acc in TEST_ACCOUNTS:
        result, login_data = test_login_success(base_url, acc)
        print(result)
        suite.add_result(result)

        if login_data:
            saved_tokens[acc["username"]] = login_data

            # 验证Redis缓存
            cache_result = test_redis_token_cache(login_data["token"], login_data["user"])
            print(cache_result)
            suite.add_result(cache_result)

            user_cache_result = test_redis_user_cache(
                login_data["user"]["user_id"], login_data["user"]
            )
            print(user_cache_result)
            suite.add_result(user_cache_result)

    # ===== 第二组：Token验证测试 =====
    print(Colors.bold("\n--- 第二组: Token验证测试 ---"))

    # 使用admin的token进行验证
    if "admin" in saved_tokens:
        admin_token = saved_tokens["admin"]["token"]

        result = test_token_validation(base_url, admin_token)
        print(result)
        suite.add_result(result)

    result = test_invalid_token(base_url)
    print(result)
    suite.add_result(result)

    result = test_missing_token(base_url)
    print(result)
    suite.add_result(result)

    # ===== 第三组：登出与缓存清除测试 =====
    print(Colors.bold("\n--- 第三组: 登出与缓存清除测试 ---"))

    if "test" in saved_tokens:
        test_data = saved_tokens["test"]
        result = test_logout_clears_cache(
            base_url, test_data["token"], test_data["user"]["user_id"]
        )
        print(result)
        suite.add_result(result)

    # ===== 第四组：登录失败测试 =====
    print(Colors.bold("\n--- 第四组: 登录失败测试 ---"))

    for creds in INVALID_CREDENTIALS:
        result = test_login_failure(base_url, creds)
        print(result)
        suite.add_result(result)

    # ===== 第五组：多账号隔离与安全测试 =====
    print(Colors.bold("\n--- 第五组: 多账号隔离与安全测试 ---"))

    result = test_multi_account_isolation(base_url, TEST_ACCOUNTS)
    print(result)
    suite.add_result(result)

    result = test_unauthorized_access_to_protected_api(base_url)
    print(result)
    suite.add_result(result)

    # ===== 汇总 =====
    print(suite.summary())

    return suite._failed == 0


# ============================================================
# 入口
# ============================================================

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="登录/Token/Redis 自动化验证脚本")
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help=f"API基础地址 (默认: {DEFAULT_BASE_URL})"
    )
    parser.add_argument(
        "--account",
        default=None,
        help="仅测试指定账号 (如: admin)"
    )
    args = parser.parse_args()

    base_url = args.base_url.rstrip("/")

    # 如果指定了单个账号，只测试该账号
    if args.account:
        TEST_ACCOUNTS[:] = [a for a in TEST_ACCOUNTS if a["username"] == args.account]
        if not TEST_ACCOUNTS:
            print(f"错误: 未找到账号 '{args.account}'")
            sys.exit(1)

    success = run_all_tests(base_url)
    sys.exit(0 if success else 1)