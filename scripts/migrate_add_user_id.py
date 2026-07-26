"""第1轮迭代：为5张表添加user_id列"""
import sys
sys.path.insert(0, '.')
from data.database import get_database
from sqlalchemy import text

db = get_database()
with db.engine.connect() as conn:
    for table in ['requirements', 'bugs', 'test_runs', 'test_executions', 'suite_case_relations']:
        try:
            conn.execute(text(f"ALTER TABLE {table} ADD COLUMN user_id VARCHAR(50) DEFAULT ''"))
            conn.execute(text(f"CREATE INDEX ix_{table}_user_id ON {table} (user_id)"))
            print(f'OK: Added user_id to {table}')
        except Exception as e:
            msg = str(e)
            if 'Duplicate' in msg or 'already exists' in msg:
                print(f'SKIP: {table} - column already exists')
            else:
                print(f'ERR: {table} - {msg}')
    conn.commit()
    print('Done')