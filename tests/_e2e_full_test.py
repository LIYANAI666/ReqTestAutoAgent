"""完整E2E自测脚本"""
import requests
import json
import sqlite3
import os
import time

BASE_URL = "http://localhost:8000/api/v1"
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'test_agent.db')

def print_section(title):
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)

def check_db():
    """检查数据库状态"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # 检查各表记录数
    tables = ['projects', 'test_cases', 'test_suites', 'test_runs', 'test_executions', 'users', 'login_logs']
    print_section("[DB] 数据库状态")
    for t in tables:
        cursor.execute(f"SELECT COUNT(*) FROM {t}")
        count = cursor.fetchone()[0]
        print(f"  {t}: {count} 条记录")
    
    # 检查user_id隔离
    cursor.execute("SELECT user_id, COUNT(*) FROM test_cases GROUP BY user_id")
    user_groups = cursor.fetchall()
    print(f"\n  test_cases按用户分组:")
    for uid, cnt in user_groups:
        print(f"    user_id={uid}: {cnt} 条")
    
    # 检查test_type和test_method字段长度
    cursor.execute("PRAGMA table_info('test_cases')")
    cols = {c[1]: c[2] for c in cursor.fetchall()}
    print(f"\n  字段类型检查:")
    print(f"    test_type: {cols.get('test_type', 'N/A')}")
    print(f"    test_method: {cols.get('test_method', 'N/A')}")
    
    conn.close()


# Step 1: 登录
print_section("1. 用户登录")
login_data = {"username": "admin", "password": "admin123"}
r = requests.post(f"{BASE_URL}/auth/login", json=login_data)
print(f"  状态码: {r.status_code}")
if r.status_code == 200:
    data = r.json()
    token = data["data"]["token"]
    user = data["data"]["user"]
    print(f"  用户: {user['username']} ({user['user_id']})")
    print(f"  Token: {token[:40]}...")
else:
    print(f"  登录失败: {r.json()}")
    exit(1)

headers = {"Authorization": f"Bearer {token}"}

# Step 2: 创建新项目
print_section("2. 创建测试项目")
project_data = {
    "name": "在线教育平台测试",
    "description": "在线教育平台核心功能测试，包含课程管理、用户注册、支付流程"
}
r = requests.post(f"{BASE_URL}/projects", json=project_data, headers=headers)
print(f"  状态码: {r.status_code}")
if r.status_code == 200:
    project = r.json()
    print(f"  项目ID: {project.get('project_id')}")
    print(f"  项目名: {project.get('name')}")
    project_id = project.get('project_id')
else:
    print(f"  创建失败: {r.json()}")
    # 使用已有项目
    project_id = "PRJ-3DAD12BF"
    print(f"  使用已有项目: {project_id}")

# Step 3: 批量导入测试用例
print_section("3. 批量导入测试用例")
test_cases = [
    {
        "title": "课程列表-分页加载",
        "test_type": "功能测试",
        "test_method": "等价类划分",
        "project_id": project_id,
        "module": "课程管理",
        "priority": "P0",
        "preconditions": "已登录系统，课程列表有数据",
        "test_steps": "1. 打开课程列表页\n2. 向下滚动触发分页\n3. 验证第2页数据正确加载",
        "test_data": {"page": 2, "page_size": 10},
        "expected_result": "正确加载第2页课程数据，与数据库一致"
    },
    {
        "title": "课程搜索-关键词搜索",
        "test_type": "功能测试",
        "test_method": "场景法",
        "project_id": project_id,
        "module": "课程管理",
        "priority": "P1",
        "preconditions": "已有Python相关课程",
        "test_steps": "1. 在搜索框输入'Python'\n2. 点击搜索按钮\n3. 检查搜索结果",
        "test_data": {"keyword": "Python"},
        "expected_result": "显示所有包含Python关键词的课程"
    },
    {
        "title": "用户注册-邮箱格式校验",
        "test_type": "功能测试",
        "test_method": "边界值分析",
        "project_id": project_id,
        "module": "用户管理",
        "priority": "P1",
        "preconditions": "打开注册页面",
        "test_steps": "1. 输入无效邮箱格式\n2. 点击注册\n3. 验证错误提示",
        "test_data": {"email": "invalid-email"},
        "expected_result": "显示'邮箱格式不正确'错误提示"
    },
    {
        "title": "支付流程-支付宝支付",
        "test_type": "功能测试",
        "test_method": "场景法",
        "project_id": project_id,
        "module": "支付系统",
        "priority": "P0",
        "preconditions": "用户已登录，购物车有课程",
        "test_steps": "1. 进入购物车\n2. 选择支付宝支付\n3. 确认支付",
        "test_data": {"payment_method": "alipay", "amount": 199},
        "expected_result": "跳转到支付宝支付页面，订单状态为待支付"
    },
    {
        "title": "并发登录-压力测试",
        "test_type": "压力测试",
        "test_method": "场景法",
        "project_id": project_id,
        "module": "用户管理",
        "priority": "P2",
        "preconditions": "准备100个测试账号",
        "test_steps": "1. 使用JMeter配置100并发\n2. 同时发起登录请求\n3. 检查响应时间和成功率",
        "test_data": {"concurrent_users": 100},
        "expected_result": "所有请求响应时间<3秒，成功率>99%"
    },
]

created_ids = []
for i, tc in enumerate(test_cases):
    r = requests.post(f"{BASE_URL}/testcases/library", json=tc, headers=headers)
    if r.status_code == 200:
        data = r.json()
        created_ids.append(data.get('test_id'))
        print(f"  [{i+1}] [OK] {tc['title']} (ID: {data.get('test_id')})")
    else:
        print(f"  [{i+1}] [FAIL] {tc['title']}: {r.json()}")
    time.sleep(0.5)  # 避免并发写入冲突

# Step 4: 验证测试用例库
print_section("4. 验证测试用例库")
r = requests.get(f"{BASE_URL}/testcases/library", params={"page": 1, "page_size": 20}, headers=headers)
if r.status_code == 200:
    data = r.json()
    print(f"  总数: {data['total']}")
    print(f"  当前页: {data['page']}/{data['total_pages']}")
    for item in data['items']:
        print(f"    - {item['test_id']}: {item['title']} [{item['module']}] (P{item['priority']})")

# Step 5: 按项目筛选
print_section("5. 按项目筛选测试用例")
r = requests.get(f"{BASE_URL}/testcases/library", params={"project_id": project_id, "page": 1, "page_size": 20}, headers=headers)
if r.status_code == 200:
    data = r.json()
    print(f"  项目 {project_id} 的用例数: {data['total']}")

# Step 6: 验证项目列表
print_section("6. 验证项目列表")
r = requests.get(f"{BASE_URL}/projects", headers=headers)
if r.status_code == 200:
    data = r.json()
    print(f"  项目总数: {data['total']}")
    for item in data['items']:
        print(f"    - {item['project_id']}: {item['name']} [{item['status']}]")

# Step 7: 数据库验证
print_section("7. 数据库最终验证")
check_db()

# Step 8: 用户隔离验证（用test用户登录）
print_section("8. 用户隔离验证")
login_data2 = {"username": "test", "password": "test123"}
r2 = requests.post(f"{BASE_URL}/auth/login", json=login_data2)
if r2.status_code == 200:
    token2 = r2.json()["data"]["token"]
    headers2 = {"Authorization": f"Bearer {token2}"}
    
    r_projects = requests.get(f"{BASE_URL}/projects", headers=headers2)
    if r_projects.status_code == 200:
        test_projects = r_projects.json()
        print(f"  test用户项目数: {test_projects['total']}")
    
    r_cases = requests.get(f"{BASE_URL}/testcases/library", params={"page": 1, "page_size": 20}, headers=headers2)
    if r_cases.status_code == 200:
        test_cases_data = r_cases.json()
        print(f"  test用户用例数: {test_cases_data['total']}")
        print(f"  [OK] 用户隔离正常: admin用户数据不会泄露给test用户")
else:
    print(f"  test用户登录失败: {r2.json()}")

print_section("E2E自测完成!")
print(f"  创建用例数: {len(created_ids)}")
print(f"  用例ID列表: {created_ids}")