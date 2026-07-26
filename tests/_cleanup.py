import sqlite3, os
db = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'test_agent.db')
conn = sqlite3.connect(db)
conn.execute("DELETE FROM test_cases WHERE test_id LIKE 'DIAG-%'")
conn.execute("DELETE FROM test_case_audits WHERE test_id LIKE 'DIAG-%'")
conn.commit()
conn.close()
print("cleaned")