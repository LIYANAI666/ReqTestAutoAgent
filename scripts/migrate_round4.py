"""第4轮迭代：字段语义优化 + 约束补充"""
import sys
sys.path.insert(0, '.')
from data.database import get_database
from sqlalchemy import text

db = get_database()
with db.engine.connect() as conn:
    # 1. pytest_code → automation_code
    try:
        conn.execute(text("ALTER TABLE test_cases CHANGE COLUMN pytest_code automation_code TEXT"))
        print('OK: pytest_code renamed to automation_code')
    except Exception as e:
        print(f'SKIP: {e}')

    # 2. 添加 NOT NULL 约束到关键字段
    not_null_fields = [
        ("ALTER TABLE test_cases MODIFY COLUMN test_type VARCHAR(50) NOT NULL", "test_type"),
        ("ALTER TABLE test_cases MODIFY COLUMN test_method VARCHAR(50) NOT NULL", "test_method"),
        ("ALTER TABLE test_case_audits MODIFY COLUMN action VARCHAR(50) NOT NULL", "action"),
    ]
    for sql, col in not_null_fields:
        try:
            conn.execute(text(sql))
            print(f'OK: {col} set to NOT NULL')
        except Exception as e:
            print(f'ERR: {col} - {e}')

    conn.commit()
    print('Done')