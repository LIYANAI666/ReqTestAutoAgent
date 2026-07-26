"""
检查数据库中的测试用户
"""
import pymysql
import sys
import io

# Windows控制台编码处理
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

try:
    # 连接数据库
    connection = pymysql.connect(
        host='localhost',
        port=3306,
        user='root',
        password='123456',
        database='reqtestautoagent',
        charset='utf8mb4'
    )

    cursor = connection.cursor()

    # 查询用户信息
    print("\n" + "="*60)
    print("数据库中的用户信息")
    print("="*60)

    cursor.execute("SELECT user_id, username, email, phone, nickname, is_active FROM users WHERE is_deleted = 0")
    users = cursor.fetchall()

    if users:
        print(f"\n{'用户ID':<15} {'用户名':<20} {'邮箱':<25} {'手机号':<15} {'昵称':<15} {'激活':<5}")
        print("-"*100)
        for user in users:
            user_id, username, email, phone, nickname, is_active = user
            print(f"{user_id:<15} {str(username):<20} {str(email or 'N/A'):<25} {str(phone or 'N/A'):<15} {str(nickname or 'N/A'):<15} {'是' if is_active else '否':<5}")
    else:
        print("\n没有找到用户数据")

    cursor.close()
    connection.close()

except Exception as e:
    print(f"\n错误: {e}")
