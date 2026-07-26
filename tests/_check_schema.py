"""检查数据库表结构和数据"""
import sqlite3
import os
import json

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'test_agent.db')

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# 1. 列出所有表
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
tables = [t[0] for t in cursor.fetchall()]
print("=" * 60)
print("数据库表列表:")
for t in tables:
    print(f"  - {t}")

# 2. 检查每个表的列信息
print("\n" + "=" * 60)
print("各表结构:")
for table in tables:
    cursor.execute(f"PRAGMA table_info('{table}')")
    columns = cursor.fetchall()
    print(f"\n  [{table}] ({len(columns)} 列)")
    for col in columns:
        # cid, name, type, notnull, dflt_value, pk
        pk_flag = " [PK]" if col[5] else ""
        print(f"    {col[1]} ({col[2]}){pk_flag}")

# 3. 检查每个表的记录数
print("\n" + "=" * 60)
print("各表记录数:")
for table in tables:
    cursor.execute(f"SELECT COUNT(*) FROM '{table}'")
    count = cursor.fetchone()[0]
    print(f"  {table}: {count} 条")

# 4. 检查关键表数据
print("\n" + "=" * 60)
print("关键表数据示例:")

# projects表
if 'projects' in tables:
    cursor.execute("SELECT * FROM projects LIMIT 5")
    rows = cursor.fetchall()
    cursor.execute("PRAGMA table_info('projects')")
    cols = [c[1] for c in cursor.fetchall()]
    print(f"\n  [projects] ({len(rows)} 条):")
    for row in rows:
        print(f"    {dict(zip(cols, row))}")

# test_cases表
if 'test_cases' in tables:
    cursor.execute("SELECT test_id, title, module, priority, project_id, user_id FROM test_cases LIMIT 10")
    rows = cursor.fetchall()
    print(f"\n  [test_cases] ({len(rows)} 条样本):")
    for row in rows:
        print(f"    test_id={row[0]}, title={row[1]}, module={row[2]}, priority={row[3]}, project_id={row[4]}, user_id={row[5]}")

# test_suites表
if 'test_suites' in tables:
    cursor.execute("SELECT suite_id, name, project_id, user_id FROM test_suites LIMIT 5")
    rows = cursor.fetchall()
    print(f"\n  [test_suites] ({len(rows)} 条):")
    for row in rows:
        print(f"    suite_id={row[0]}, name={row[1]}, project_id={row[2]}, user_id={row[3]}")

# users表
if 'users' in tables:
    cursor.execute("SELECT * FROM users LIMIT 5")
    rows = cursor.fetchall()
    cursor.execute("PRAGMA table_info('users')")
    cols = [c[1] for c in cursor.fetchall()]
    print(f"\n  [users] ({len(rows)} 条):")
    for row in rows:
        print(f"    {dict(zip(cols, row))}")

conn.close()
print("\n" + "=" * 60)
print("Schema检查完成!")