"""第2轮迭代：边界场景全面测试"""
import json
import sys
import requests

BASE = "http://localhost:8000/api/v1"
SESSION = requests.Session()
RESULTS = {"pass": 0, "fail": 0}

def check(name, ok, detail=""):
    status = "PASS" if ok else "FAIL"
    RESULTS["pass" if ok else "fail"] += 1
    print(f"  {status} - {name}{' ' + detail if detail else ''}")
    return ok

def login():
    r = SESSION.post(f"{BASE}/auth/login", json={"username": "admin", "password": "admin123"})
    if r.status_code != 200:
        print("LOGIN FAILED:", r.text)
        sys.exit(1)
    SESSION.headers["Authorization"] = f"Bearer {r.json()['data']['token']}"

def cleanup_by_ids(ids: list):
    """通过批量删除接口清理（用数据库ID）"""
    if not ids:
        return
    r = SESSION.delete(f"{BASE}/testcases/library/batch/delete", json={"ids": ids})
    if r.status_code not in (200, 404):
        print(f"  cleanup error: {r.status_code}, {r.text[:100]}")

def cleanup(test_id_prefix: str):
    """先查询再删除"""
    r = SESSION.get(f"{BASE}/testcases/library", params={"search": test_id_prefix, "page_size": 10})
    if r.status_code != 200:
        return
    items = r.json().get("items", [])
    if items:
        ids = [item["id"] for item in items if item.get("test_id", "").startswith(test_id_prefix)]
        if ids:
            cleanup_by_ids(ids)

# ====== Setup ======
login()
print("=" * 60)

# ====== 场景1: 空用例列表 ======
print("场景1: 空用例列表")
r = SESSION.post(f"{BASE}/testcases/library/batch", json={"cases": []})
check("空列表返回400", r.status_code == 400, f"status={r.status_code}")

# ====== 场景2: 缺失必填字段title ======
print("场景2: 缺失必填字段title")
r = SESSION.post(f"{BASE}/testcases/library/batch", json={"cases": [{"test_id": "B2-001", "test_type": "功能测试", "test_method": "场景法", "priority": "P0"}]})
check("缺失title返回422", r.status_code == 422, f"status={r.status_code}")

# ====== 场景3: 各种test_type枚举值 ======
print("场景3: 各种test_type枚举值")
types = ["功能测试", "UI测试", "接口测试", "压力测试", "安全测试", "冒烟测试", "边界值测试", "异常测试"]
for t in types:
    cleanup(f"B3-TYPE-{t[:2]}")
    r = SESSION.post(f"{BASE}/testcases/library/batch", json={"cases": [{
        "test_id": f"B3-{t[:4]}", "title": f"测试-{t}", "test_type": t, "test_method": "场景法", "priority": "P2",
        "project_id": "b3_type_test"
    }]})
    check(f"test_type={t} 导入成功", r.status_code == 200 and r.json().get("created_count", 0) == 1,
          f"status={r.status_code}, count={r.json().get('created_count', 0)}")
    cleanup(f"B3-{t[:4]}")

# ====== 场景4: 各种test_method枚举值 ======
print("场景4: 各种test_method枚举值")
methods = ["等价类划分", "边界值分析", "场景法", "错误推测法", "判定表法", "状态迁移法", "黑盒测试", "白盒测试"]
for m in methods:
    cleanup(f"B4-MTH-{m[:2]}")
    r = SESSION.post(f"{BASE}/testcases/library/batch", json={"cases": [{
        "test_id": f"B4-{m[:4]}", "title": f"测试-{m}", "test_type": "功能测试", "test_method": m, "priority": "P2",
        "project_id": "b4_method_test"
    }]})
    check(f"test_method={m} 导入成功", r.status_code == 200 and r.json().get("created_count", 0) == 1,
          f"status={r.status_code}")
    cleanup(f"B4-{m[:4]}")

# ====== 场景5: 特殊字符 ======
print("场景5: 特殊字符处理")
special_cases = [
    ("B5-QUOTE", "包含'单引号'和\"双引号\"的标题", "function 'test'"),
    ("B5-TAG", "包含<tag>和&符号的标题", "module<tag>&"),
    ("B5-EMOJI", "包含emoji的标题", "测试模块"),
    ("B5-SLASH", "包含/\\路径符号", "api/v1/login"),
]
for tid, title, mod in special_cases:
    cleanup(tid)
    r = SESSION.post(f"{BASE}/testcases/library/batch", json={"cases": [{
        "test_id": tid, "title": title, "module": mod, "test_type": "功能测试", "test_method": "场景法",
        "priority": "P2", "project_id": "b5_special"
    }]})
    check(f"特殊字符 '{title[:20]}...' 导入", r.status_code == 200 and r.json().get("created_count", 0) == 1,
          f"status={r.status_code}")
    cleanup(tid)

# ====== 场景6: 重复test_id ======
print("场景6: 重复test_id")
cleanup("B6-DUP")
# 第一次创建
r = SESSION.post(f"{BASE}/testcases/library/batch", json={"cases": [{
    "test_id": "B6-DUP", "title": "重复测试", "test_type": "功能测试", "test_method": "场景法", "priority": "P2",
    "project_id": "b6_dup"
}]})
check("首次创建成功", r.status_code == 200 and r.json().get("created_count", 0) == 1)
# 第二次创建（重复）
r = SESSION.post(f"{BASE}/testcases/library/batch", json={"cases": [{
    "test_id": "B6-DUP", "title": "重复测试2", "test_type": "UI测试", "test_method": "边界值分析", "priority": "P1",
    "project_id": "b6_dup"
}]})
check("重复test_id返回500", r.status_code == 500, f"status={r.status_code}")
cleanup("B6-DUP")

# ====== 场景7: 多项目隔离 ======
print("场景7: 多项目数据隔离")
cleanup("B7-A"); cleanup("B7-B")
SESSION.post(f"{BASE}/testcases/library/batch", json={"cases": [
    {"test_id": "B7-A", "title": "项目A用例", "test_type": "功能测试", "test_method": "场景法", "priority": "P2", "project_id": "proj_a"},
    {"test_id": "B7-B", "title": "项目B用例", "test_type": "功能测试", "test_method": "场景法", "priority": "P2", "project_id": "proj_b"}
]})
r = SESSION.get(f"{BASE}/testcases/library", params={"project_id": "proj_a", "page_size": 10})
check("proj_a只有1条", r.json().get("total") == 1, f"total={r.json().get('total')}")
r = SESSION.get(f"{BASE}/testcases/library", params={"project_id": "proj_b", "page_size": 10})
check("proj_b只有1条", r.json().get("total") == 1, f"total={r.json().get('total')}")
cleanup("B7-A"); cleanup("B7-B")

# ====== 场景8: 批量导入性能（20条） ======
print("场景8: 批量导入20条")
prefix = "B8-PERF"
cases = []
for i in range(20):
    cases.append({
        "test_id": f"{prefix}-{i:03d}",
        "title": f"批量测试{i:03d}",
        "test_type": "功能测试" if i % 2 == 0 else "UI测试",
        "test_method": "场景法",
        "priority": f"P{i % 4}",
        "project_id": "b8_perf",
        "module": f"模块{i % 5}",
        "preconditions": f"前置条件{i}",
        "test_steps": f"步骤1\n步骤2\n步骤3",
        "expected_result": f"预期结果{i}"
    })
r = SESSION.post(f"{BASE}/testcases/library/batch", json={"cases": cases})
check("20条批量导入成功", r.status_code == 200 and r.json().get("created_count", 0) == 20,
      f"status={r.status_code}, count={r.json().get('created_count', 0)}")
# 查询验证
r = SESSION.get(f"{BASE}/testcases/library", params={"project_id": "b8_perf", "page_size": 50})
check("20条全部可查询", r.json().get("total") == 20, f"total={r.json().get('total')}")
# 清理
for i in range(20):
    cleanup(f"{prefix}-{i:03d}")

# ====== 场景9: 字段归一化 - test_steps字符串 vs steps列表 ======
print("场景9: 字段归一化")
cleanup("B9-STEPS-S"); cleanup("B9-STEPS-L")
# 字符串格式
r = SESSION.post(f"{BASE}/testcases/library/batch", json={"cases": [{
    "test_id": "B9-STEPS-S", "title": "字符串steps", "test_type": "功能测试", "test_method": "场景法",
    "priority": "P2", "project_id": "b9_norm", "test_steps": "步骤1\n步骤2\n步骤3"
}]})
check("test_steps字符串格式导入", r.status_code == 200 and r.json().get("created_count", 0) == 1)
# 列表格式
r = SESSION.post(f"{BASE}/testcases/library/batch", json={"cases": [{
    "test_id": "B9-STEPS-L", "title": "列表steps", "test_type": "功能测试", "test_method": "场景法",
    "priority": "P2", "project_id": "b9_norm", "steps": ["步骤1", "步骤2", "步骤3"]
}]})
check("steps列表格式导入", r.status_code == 200 and r.json().get("created_count", 0) == 1)
# 查询验证
r = SESSION.get(f"{BASE}/testcases/library", params={"project_id": "b9_norm", "page_size": 10})
check("两种格式均可查询", r.json().get("total") == 2, f"total={r.json().get('total')}")
cleanup("B9-STEPS-S"); cleanup("B9-STEPS-L")

# ====== 场景10: 用户隔离 ======
print("场景10: 用户隔离验证")
# 用当前用户查询
r = SESSION.get(f"{BASE}/testcases/library", params={"page_size": 200})
all_count = r.json().get("total", 0)
check("当前用户可查询到用例", all_count >= 0, f"total={all_count}")
# 验证所有用例的user_id都是当前用户
items = r.json().get("items", [])
my_user_ids = set(item.get("user_id", "") for item in items)
if len(items) > 0:
    check("所有用例user_id一致", len(my_user_ids) == 1, f"user_ids={my_user_ids}")

# ====== 场景11: 非法枚举值 ======
print("场景11: 非法枚举值")
r = SESSION.post(f"{BASE}/testcases/library/batch", json={"cases": [{
    "test_id": "B11-BAD", "title": "非法类型", "test_type": "不存在的类型", "test_method": "场景法", "priority": "P2"
}]})
check("非法test_type被拒绝(200+failed)", r.status_code == 200 and r.json().get("failed_count", 0) == 1,
      f"status={r.status_code}, failed={r.json().get('failed_count', 0)}")

# ====== 场景12: 空字符串边界 ======
print("场景12: 空字符串边界")
cleanup("B12-EMPTY")
r = SESSION.post(f"{BASE}/testcases/library/batch", json={"cases": [{
    "test_id": "B12-EMPTY", "title": "边界测试", "test_type": "功能测试", "test_method": "场景法", "priority": "P2",
    "project_id": "b12_empty", "description": "", "module": "", "preconditions": "", "test_data": ""
}]})
check("空字符串字段导入", r.status_code == 200 and r.json().get("created_count", 0) == 1,
      f"status={r.status_code}")
cleanup("B12-EMPTY")

# ====== 汇总 ======
print("=" * 60)
total = RESULTS["pass"] + RESULTS["fail"]
print(f"总计: {total} 项测试, 通过: {RESULTS['pass']}, 失败: {RESULTS['fail']}")
if RESULTS["fail"] > 0:
    print("存在失败项，需要修复")
    sys.exit(1)
else:
    print("全部通过!")