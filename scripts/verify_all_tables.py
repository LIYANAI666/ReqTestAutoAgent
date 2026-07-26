"""全量验证：检查所有业务表是否包含user_id字段"""
import sys
sys.path.insert(0, '.')
from data.database import get_database
from sqlalchemy import text

db = get_database()

# 所有需要包含user_id的业务表
expected_tables = [
    'requirements',
    'bugs',
    'test_cases',
    'test_suites',
    'test_runs',
    'test_executions',
    'test_case_audits',
    'suite_case_relations',
    'projects',
]

print("=" * 70)
print("全量验证：业务表 user_id 字段完整性检查")
print("=" * 70)

all_ok = True
with db.engine.connect() as conn:
    # 获取所有表
    result = conn.execute(text("SHOW TABLES"))
    all_tables = [row[0] for row in result.fetchall()]
    print(f"\n数据库总表数: {len(all_tables)}")
    print(f"表列表: {', '.join(all_tables)}")

    print(f"\n{'Table':<30s} {'user_id':<12s} {'Index':<12s} {'Status'}")
    print("-" * 70)

    for table in expected_tables:
        if table not in all_tables:
            print(f"{table:<30s} {'N/A':<12s} {'N/A':<12s} MISSING TABLE")
            all_ok = False
            continue

        # 检查user_id列
        result = conn.execute(text(f"DESCRIBE {table}"))
        columns = {row[0]: row for row in result.fetchall()}
        has_user_id = 'user_id' in columns

        # 检查user_id索引
        result = conn.execute(text(f"SHOW INDEX FROM {table} WHERE Column_name = 'user_id'"))
        has_index = result.fetchone() is not None

        status = "OK" if (has_user_id and has_index) else "MISSING"
        if status != "OK":
            all_ok = False

        print(f"{table:<30s} {'YES' if has_user_id else 'NO':<12s} {'YES' if has_index else 'NO':<12s} {status}")

print("\n" + "=" * 70)
if all_ok:
    print("所有业务表 user_id 字段完整性验证通过!")
else:
    print("存在缺少 user_id 字段的表，请检查!")
print("=" * 70)