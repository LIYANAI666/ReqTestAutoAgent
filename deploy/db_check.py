import sqlite3
conn = sqlite3.connect('data/reqtestagent.db')
c = conn.cursor()
print('=== 用例 user_id 分布 ===')
for row in c.execute('SELECT user_id, COUNT(*) FROM test_cases GROUP BY user_id'):
    print(f'  {row[0]}: {row[1]}条')
print('=== 用例详情 ===')
for row in c.execute('SELECT id, test_id, user_id, title FROM test_cases LIMIT 10'):
    print(f'  id={row[0]} | test_id={row[1]} | user_id={row[2]} | {row[3]}')
conn.close()