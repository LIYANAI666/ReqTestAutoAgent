"""第5轮迭代：创建项目表"""
import sys
sys.path.insert(0, '.')
from data.database import get_database
from sqlalchemy import text

db = get_database()
with db.engine.connect() as conn:
    # 创建 projects 表
    try:
        conn.execute(text("""
            CREATE TABLE projects (
                id INT AUTO_INCREMENT PRIMARY KEY,
                project_id VARCHAR(50) NOT NULL UNIQUE,
                name VARCHAR(200) NOT NULL,
                description TEXT,
                user_id VARCHAR(50) NOT NULL,
                status VARCHAR(20) DEFAULT 'active',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                INDEX ix_projects_project_id (project_id),
                INDEX ix_projects_user_id (user_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """))
        print('OK: Created projects table')
    except Exception as e:
        print(f'SKIP: {e}')

    conn.commit()
    print('Done')

    # 验证
    print('\n=== Verification ===')
    result = conn.execute(text("SHOW TABLES LIKE 'projects'")).fetchone()
    print(f'projects table exists: {result is not None}')
    result = conn.execute(text("DESCRIBE projects")).fetchall()
    for c in result:
        print(f'  {str(c[0]):20s} {str(c[1]):20s}')