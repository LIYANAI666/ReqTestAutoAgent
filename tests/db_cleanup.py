"""直接清理数据库中的e2e测试数据"""
import pymysql

conn = pymysql.connect(
    host='localhost',
    user='root',
    password='123456',
    database='reqtestautoagent'
)
cur = conn.cursor()

# Check what's there
cur.execute("SELECT test_id, id FROM test_cases WHERE test_id LIKE 'e2e-import-%'")
rows = cur.fetchall()
print(f"Found {len(rows)} stale records:")
for row in rows:
    print(f"  test_id={row[0]}, id={row[1]}")

# Delete audits
cur.execute("DELETE FROM test_case_audits WHERE test_id LIKE 'e2e-import-%'")
print(f"Deleted {cur.rowcount} audit records")

# Delete cases
cur.execute("DELETE FROM test_cases WHERE test_id LIKE 'e2e-import-%'")
print(f"Deleted {cur.rowcount} case records")

conn.commit()
conn.close()
print("Cleanup done")