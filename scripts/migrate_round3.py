"""第3轮迭代：枚举类型修正 + 索引去重"""
import sys
sys.path.insert(0, '.')
from data.database import get_database
from sqlalchemy import text

db = get_database()
with db.engine.connect() as conn:
    # 1. 将 test_cases 的 ENUM 改为 VARCHAR
    alterations = [
        ("ALTER TABLE test_cases MODIFY COLUMN priority VARCHAR(10) NOT NULL DEFAULT 'P2'", "priority"),
        ("ALTER TABLE test_cases MODIFY COLUMN status VARCHAR(20) NOT NULL DEFAULT 'GENERATED'", "status"),
    ]
    for sql, col in alterations:
        try:
            conn.execute(text(sql))
            print(f'OK: {col} changed to VARCHAR')
        except Exception as e:
            print(f'ERR: {col} - {e}')

    # 2. 删除 users 表的重复索引
    drop_indexes = [
        "DROP INDEX ix_users_username ON users",
        "DROP INDEX ix_users_email ON users",
    ]
    for sql in drop_indexes:
        try:
            conn.execute(text(sql))
            print(f'OK: Dropped {sql.split()[2]}')
        except Exception as e:
            print(f'SKIP: {e}')

    conn.commit()
    print('Done')

    # 验证
    print('\n=== Verification ===')
    result = conn.execute(text("SHOW COLUMNS FROM test_cases LIKE 'priority'")).fetchone()
    print(f'priority: {result[1]}')
    result = conn.execute(text("SHOW COLUMNS FROM test_cases LIKE 'status'")).fetchone()
    print(f'status: {result[1]}')
    result = conn.execute(text("SHOW INDEX FROM users")).fetchall()
    print(f'users indexes: {len(result)}')
    for r in result:
        print(f'  {r[2]} ({r[4]}) unique={r[1]}')