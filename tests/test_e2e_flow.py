"""端到端测试：登录→创建项目→生成用例→导入用例库→验证数据持久化"""
import requests, json, sys, sqlite3

BASE_URL = "http://localhost:8000/api/v1"

class Tester:
    def __init__(self):
        self.token = None

    def api(self, method, path, **kwargs):
        headers = kwargs.pop("headers", {})
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        headers["Content-Type"] = "application/json"
        return requests.request(method, f"{BASE_URL}{path}", headers=headers, **kwargs)

    def step(self, name):
        print(f"\n{'='*60}")
        print(f"  {name}")
        print(f"{'='*60}")

    def check(self, resp, expected_status=200):
        if resp.status_code != expected_status:
            print(f"  FAIL: 期望 {expected_status}, 实际 {resp.status_code}")
            print(f"  Response: {resp.text[:500]}")
            return False
        print(f"  OK: {resp.status_code}")
        return True

    def run(self):
        self._step1_login()
        project = self._step2_create_project()
        self._step3_list_projects()
        self._step4_create_testcases(project)
        self._step5_query_library(project)
        self._step6_verify_database(project)
        self._step7_relogin_verify(project)
        self._step8_user_isolation()
        print("\n" + "="*60)
        print("  端到端测试完成!")
        print("="*60)

    def _step1_login(self):
        self.step("1. 登录")
        resp = self.api("POST", "/auth/login", json={"username": "admin", "password": "admin123"})
        if self.check(resp):
            data = resp.json()
            self.token = data["data"]["token"]
            print(f"  用户: {data['data']['user']['username']} (ID: {data['data']['user']['user_id']})")
        else:
            sys.exit(1)

    def _step2_create_project(self):
        self.step("2. 创建项目")
        resp = self.api("POST", "/projects", json={
            "name": "电商系统V2.0测试",
            "description": "电商系统V2.0版本的功能测试项目"
        })
        if self.check(resp, 200) or resp.status_code == 201:
            project = resp.json()
            print(f"  项目ID: {project['project_id']}")
            print(f"  项目名称: {project['name']}")
            print(f"  用户ID: {project['user_id']}")
            return project
        else:
            print(f"  响应: {resp.text[:500]}")
            sys.exit(1)

    def _step3_list_projects(self):
        self.step("3. 获取项目列表（验证用户隔离）")
        resp = self.api("GET", "/projects")
        if self.check(resp):
            data = resp.json()
            print(f"  项目总数: {data['total']}")
            for p in data["items"]:
                print(f"    - {p['project_id']}: {p['name']} (用户: {p['user_id']})")

    def _step4_create_testcases(self, project):
        self.step("4. 创建测试用例（保存到用例库）")
        test_cases = [
            {
                "test_id": "func-001", "title": "用户登录-正向流程",
                "module": "用户管理", "priority": "P0", "test_type": "功能测试",
                "project_id": project["project_id"],
                "preconditions": "已注册用户账号",
                "test_steps": "1. 打开登录页面\n2. 输入正确的用户名和密码\n3. 点击登录按钮",
                "test_data": "用户名: admin, 密码: admin123",
                "expected_result": "登录成功，跳转到首页",
                "test_method": "场景法",
                "description": "验证用户使用正确的用户名和密码可以成功登录"
            },
            {
                "test_id": "func-002", "title": "用户登录-密码错误",
                "module": "用户管理", "priority": "P1", "test_type": "功能测试",
                "project_id": project["project_id"],
                "preconditions": "已注册用户账号",
                "test_steps": "1. 打开登录页面\n2. 输入正确的用户名和错误的密码\n3. 点击登录按钮",
                "test_data": "用户名: admin, 密码: wrongpass",
                "expected_result": "登录失败，提示密码错误",
                "test_method": "等价类划分",
                "description": "验证用户使用错误密码时无法登录并收到提示"
            },
            {
                "test_id": "func-003", "title": "商品搜索-关键词搜索",
                "module": "商品管理", "priority": "P0", "test_type": "功能测试",
                "project_id": project["project_id"],
                "preconditions": "商品数据已加载",
                "test_steps": "1. 进入商品搜索页\n2. 输入关键词\n3. 点击搜索\n4. 验证搜索结果",
                "test_data": "关键词: 手机",
                "expected_result": "显示包含关键词的商品列表",
                "test_method": "场景法",
                "description": "验证商品搜索功能能正确返回匹配结果"
            }
        ]
        for tc in test_cases:
            resp = self.api("POST", "/testcases/library", json=tc)
            if self.check(resp, 200) or resp.status_code == 201:
                created = resp.json()
                print(f"  创建成功: {tc['test_id']} - {tc['title']} (ID: {created.get('id', 'N/A')})")
            else:
                print(f"  创建失败: {tc['test_id']} - {resp.text[:200]}")

    def _step5_query_library(self, project):
        self.step("5. 查询用例库（按项目过滤）")
        resp = self.api("GET", f"/testcases/library?project_id={project['project_id']}")
        if self.check(resp):
            data = resp.json()
            items = data.get("items", data.get("results", []))
            print(f"  用例总数: {len(items)}")
            for item in items:
                print(f"    - {item.get('test_id', 'N/A')}: {item.get('title', 'N/A')} [{item.get('priority', 'N/A')}]")

    def _step6_verify_database(self, project):
        self.step("6. 验证数据库持久化")
        conn = sqlite3.connect("data/test_agent.db")
        c = conn.cursor()
        c.execute("SELECT project_id, name, user_id, status FROM projects")
        projects = c.fetchall()
        print(f"  projects表记录数: {len(projects)}")
        for p in projects:
            print(f"    {p[0]}: {p[1]} (用户: {p[2]}, 状态: {p[3]})")
        c.execute("SELECT test_id, title, module, priority, project_id, user_id FROM test_cases WHERE user_id = 'U-8E11AF92'")
        cases = c.fetchall()
        print(f"  test_cases表记录数 (admin): {len(cases)}")
        for tc in cases:
            print(f"    {tc[0]}: {tc[1]} [{tc[2]}, {tc[3]}] -> 项目: {tc[4]}, 用户: {tc[5]}")
        conn.close()

    def _step7_relogin_verify(self, project):
        self.step("7. 模拟重新登录后查询（验证数据持久化）")
        self.token = None
        resp = self.api("POST", "/auth/login", json={"username": "admin", "password": "admin123"})
        if self.check(resp):
            self.token = resp.json()["data"]["token"]
            print("  重新登录成功")
        resp = self.api("GET", "/projects")
        if self.check(resp):
            data = resp.json()
            print(f"  重新登录后项目数: {data['total']}")
            for p in data["items"]:
                print(f"    - {p['project_id']}: {p['name']}")
        resp = self.api("GET", f"/testcases/library?project_id={project['project_id']}")
        if self.check(resp):
            data = resp.json()
            items = data.get("items", data.get("results", []))
            print(f"  重新登录后用例数: {len(items)}")

    def _step8_user_isolation(self):
        self.step("8. 验证用户隔离（另一个用户看不到admin的数据）")
        self.token = None
        resp = self.api("POST", "/auth/login", json={"username": "test", "password": "test123"})
        if self.check(resp):
            self.token = resp.json()["data"]["token"]
            print("  test用户登录成功")
        resp = self.api("GET", "/projects")
        if self.check(resp):
            data = resp.json()
            print(f"  test用户项目数: {data['total']}")
            if data['total'] == 0:
                print("  用户隔离验证通过: test用户看不到admin的项目")
            else:
                for p in data["items"]:
                    print(f"    - {p['project_id']}: {p['name']} (用户: {p['user_id']})")
        resp = self.api("GET", "/testcases/library")
        if self.check(resp):
            data = resp.json()
            items = data.get("items", data.get("results", []))
            admin_items = [i for i in items if i.get('user_id') == 'U-8E11AF92']
            print(f"  test用户看到的用例数: {len(items)}")
            if len(admin_items) == 0:
                print("  用户隔离验证通过: test用户看不到admin的测试用例")
            else:
                print(f"  警告: test用户看到了admin的用例! ({len(admin_items)}条)")

if __name__ == "__main__":
    Tester().run()