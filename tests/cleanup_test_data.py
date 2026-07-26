"""Clean up test data from previous runs"""
import sqlite3, os

conn = sqlite3.connect(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'test_agent.db'))
c = conn.cursor()

c.execute("DELETE FROM test_cases WHERE test_id IN ('func-001','func-002','func-003','func-004')")
c.execute("DELETE FROM projects WHERE name LIKE '%电商系统%'")
c.execute("DELETE FROM login_logs WHERE login_at > '2026-07-15 20:00:00'")
conn.commit()
print('Cleaned up test data')

c.execute('SELECT COUNT(*) FROM test_cases')
print(f'Remaining test_cases: {c.fetchone()[0]}')
c.execute('SELECT COUNT(*) FROM projects')
print(f'Remaining projects: {c.fetchone()[0]}')
c.execute('SELECT COUNT(*) FROM login_logs')
print(f'Remaining login_logs: {c.fetchone()[0]}')

conn.close()
print('Done')