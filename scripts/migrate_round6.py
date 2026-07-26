"""第6轮迭代：为test_case_audits表添加user_id列，实现完全数据隔离"""
import sys
sys.path.insert(0, '.')
from data.database import get_database
from sqlalchemy import text

db = get_database()
with db.engine.connect() as conn:
    try:
        conn.execute(text("ALTER TABLE test_case_audits ADD COLUMN user_id VARCHAR(50) DEFAULT ''"))
        conn.execute(text("CREATE INDEX ix_test_case_audits_user_id ON test_case_audits (user_id)"))
        print('OK: Added user_id to test_case_audits')
    except Exception as e:
        msg = str(e)
        if 'Duplicate' in msg or 'already exists' in msg:
            print(f'SKIP: test_case_audits - column already exists')
        else:
            print(f'ERR: test_case_audits - {msg}')
    conn.commit()
    print('Done')