"""数据库Schema修复脚本 - 修复所有表结构问题"""
import sqlite3, os, sys

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'test_agent.db')

def fix_schema():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    print("=== 开始修复数据库Schema ===\n")
    
    # 1. 创建 projects 表（如果不存在）
    c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='projects'")
    if not c.fetchone():
        print("[1/6] 创建 projects 表...")
        c.execute('''
            CREATE TABLE projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id VARCHAR(50) NOT NULL UNIQUE,
                name VARCHAR(200) NOT NULL,
                description TEXT,
                user_id VARCHAR(50) NOT NULL,
                status VARCHAR(20) DEFAULT 'active',
                created_at DATETIME,
                updated_at DATETIME
            )
        ''')
        c.execute('CREATE INDEX ix_projects_project_id ON projects(project_id)')
        c.execute('CREATE INDEX ix_projects_user_id ON projects(user_id)')
        print("  projects 表创建成功")
    else:
        print("[1/6] projects 表已存在，跳过")
    
    # 2. 添加缺失的 user_id 列
    tables_needing_user_id = [
        ('suite_case_relations', 'VARCHAR(50)'),
        ('test_executions', 'VARCHAR(50)'),
        ('test_runs', 'VARCHAR(50)'),
        ('test_suites', 'VARCHAR(50)'),
    ]
    print("[2/6] 添加缺失的 user_id 列...")
    for table, col_type in tables_needing_user_id:
        c.execute(f"PRAGMA table_info({table})")
        cols = [col[1] for col in c.fetchall()]
        if 'user_id' not in cols:
            c.execute(f"ALTER TABLE {table} ADD COLUMN user_id {col_type}")
            print(f"  {table}.user_id 添加成功")
        else:
            print(f"  {table}.user_id 已存在，跳过")
    
    # 3. 修复 automation_code 列名（pytest_code → automation_code）
    print("[3/6] 修复 automation_code 列名...")
    c.execute("PRAGMA table_info(test_cases)")
    cols = {col[1]: col[2] for col in c.fetchall()}
    if 'pytest_code' in cols and 'automation_code' not in cols:
        c.execute("ALTER TABLE test_cases RENAME COLUMN pytest_code TO automation_code")
        print("  pytest_code → automation_code 重命名成功")
    elif 'automation_code' in cols:
        print("  automation_code 已存在，跳过")
    else:
        print("  pytest_code 和 automation_code 都不存在，添加 automation_code...")
        c.execute("ALTER TABLE test_cases ADD COLUMN automation_code TEXT")
        print("  automation_code 添加成功")
    
    # 4. 修复 test_cases.user_id 为 NOT NULL
    print("[4/6] 修复 test_cases.user_id 约束...")
    c.execute("UPDATE test_cases SET user_id = 'admin' WHERE user_id IS NULL")
    print("  已填充空 user_id 值为 'admin'")
    
    # 5. 修复 test_cases.version 为 NOT NULL
    print("[5/6] 修复 test_cases.version 约束...")
    c.execute("UPDATE test_cases SET version = 1 WHERE version IS NULL")
    print("  已填充空 version 值为 1")
    
    # 6. 添加缺失的索引
    print("[6/6] 添加缺失的索引...")
    indexes = [
        ('ix_suite_case_relations_user_id', 'suite_case_relations', 'user_id'),
        ('ix_test_executions_user_id', 'test_executions', 'user_id'),
        ('ix_test_runs_user_id', 'test_runs', 'user_id'),
        ('ix_test_suites_user_id', 'test_suites', 'user_id'),
    ]
    for idx_name, table, col in indexes:
        try:
            c.execute(f"CREATE INDEX IF NOT EXISTS {idx_name} ON {table}({col})")
            print(f"  索引 {idx_name} 创建成功")
        except Exception as e:
            print(f"  索引 {idx_name} 创建失败: {e}")
    
    conn.commit()
    
    # 验证
    print("\n=== 验证结果 ===\n")
    c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [t[0] for t in c.fetchall()]
    print(f"表总数: {len(tables)}")
    for t in tables:
        c.execute(f"SELECT COUNT(*) FROM {t}")
        count = c.fetchone()[0]
        c.execute(f"PRAGMA table_info({t})")
        cols = c.fetchall()
        has_user_id = any(col[1] == 'user_id' for col in cols)
        user_id_status = '有user_id' if has_user_id else '缺少user_id!'
        print(f"  {t}: {len(cols)} 列, {count} 条, {user_id_status}")
    
    conn.close()
    print("\n=== 修复完成 ===")

if __name__ == '__main__':
    fix_schema()