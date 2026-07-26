import sqlite3, os
db = os.path.join('data', 'test_agent.db')
conn = sqlite3.connect(db)
prefix = 'e2e-%'
conn.execute(f"DELETE FROM test_cases WHERE test_id LIKE '{prefix}'")
conn.execute(f"DELETE FROM test_case_audits WHERE test_id LIKE '{prefix}'")
conn.commit()
remaining = conn.execute(f"SELECT COUNT(*) FROM test_cases WHERE test_id LIKE '{prefix}'").fetchone()[0]
print(f"cleaned, {remaining} e2e records remaining")
conn.close()