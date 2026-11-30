"""
生产服务器用户初始化脚本 v2
修复点：
  1. 强制切换到项目根目录，避免数据库路径不一致
  2. 打印数据库路径，方便排查
  3. 已存在用户会重置密码（而非跳过）
  4. 创建后立即验证密码哈希是否可用
  5. 使用 safe_commit 避免 SQLite 锁冲突

运行方式: cd /opt/ReqTestAutoAgent && python scripts/init_users_prod.py
"""
import sys
import os
import bcrypt
from uuid import uuid4
from datetime import datetime

# 强制切换到项目根目录
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(PROJECT_ROOT)
sys.path.insert(0, PROJECT_ROOT)

from data.database import get_database, safe_commit
from data.entities.user_entity import UserEntity


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))


def main():
    # 管理员口令必须由环境变量提供，禁止硬编码
    admin_password = os.environ.get("INIT_ADMIN_PASSWORD", "")
    if not admin_password:
        raise SystemExit("请先设置环境变量 INIT_ADMIN_PASSWORD")

    # 打印关键信息
    print(f"项目根目录: {PROJECT_ROOT}")
    print(f"当前工作目录: {os.getcwd()}")

    db = get_database()
    db.create_all()

    db_url = db._config.url
    print(f"数据库地址: {db_url}")

    # 确认 SQLite 文件存在
    if db_url.startswith("sqlite"):
        db_path = db_url.replace("sqlite:///", "")
        if os.path.isabs(db_path):
            print(f"数据库文件: {db_path}")
            print(f"文件存在: {os.path.isfile(db_path)}")
        else:
            print(f"数据库文件(相对): {db_path}")

    session = db.get_session()

    created = 0
    updated = 0
    verified = 0

    users = [
        {
            "username": "admin",
            "password": admin_password,
            "email": "admin@testagent.com",
            "nickname": "管理员",
            "real_name": "系统管理员",
            "department": "技术部",
            "role": "admin",
        },
    ]

    # 演示账号：仅当 INIT_DEMO_USERS 为 1/true/yes 时才创建
    # 每个账号口令从 INIT_PASSWORD_<大写用户名> 读取，缺失则跳过，不再落默认口令
    demo_accounts = [
        {
            "username": "test",
            "email": "test@testagent.com",
            "nickname": "测试用户",
            "real_name": "测试员",
            "department": "测试部",
            "role": "user",
        },
        {
            "username": "testverifier",
            "email": "test_verifier@example.com",
            "nickname": "验证测试员",
            "department": "质量保障部",
            "role": "user",
        },
        {
            "username": "testuser_alpha",
            "email": "alpha_test@example.com",
            "nickname": "Alpha测试员",
            "department": "质量保障部",
            "role": "user",
        },
        {
            "username": "testuser_beta",
            "email": "beta_test@example.com",
            "nickname": "Beta测试员",
            "department": "研发部",
            "role": "user",
        },
        {
            "username": "testadmin_gamma",
            "email": "gamma_admin@example.com",
            "nickname": "Gamma管理员",
            "department": "技术管理部",
            "role": "admin",
        },
    ]

    if os.environ.get("INIT_DEMO_USERS", "").strip().lower() in ("1", "true", "yes"):
        for acc in demo_accounts:
            env_key = f"INIT_PASSWORD_{acc['username'].upper()}"
            pwd = os.environ.get(env_key, "")
            if not pwd:
                print(f"  [SKIP] {acc['username']} 未设置环境变量 {env_key}，跳过创建")
                continue
            users.append({**acc, "password": pwd})
    else:
        print("未开启 INIT_DEMO_USERS，跳过演示账号创建")

    try:
        for u in users:
            existing = session.query(UserEntity).filter(
                UserEntity.username == u["username"],
                UserEntity.is_deleted == False
            ).first()

            if existing:
                # 已存在 → 检查密码是否正确，不正确则重置
                if verify_password(u["password"], existing.password_hash):
                    print(f"  [OK] {u['username']} 已存在且密码正确")
                    verified += 1
                else:
                    existing.password_hash = hash_password(u["password"])
                    existing.is_active = True
                    existing.is_locked = False
                    existing.failed_login_attempts = 0
                    existing.updated_at = datetime.now()
                    safe_commit(session)
                    print(f"  [FIX] {u['username']} 密码已重置")
                    updated += 1
                continue

            # 新建用户
            new_hash = hash_password(u["password"])
            user = UserEntity(
                user_id=f"U-{str(uuid4())[:8].upper()}",
                username=u["username"],
                password_hash=new_hash,
                email=u["email"],
                nickname=u["nickname"],
                real_name=u.get("real_name", ""),
                department=u.get("department", ""),
                role=u["role"],
                is_active=True,
                is_locked=False,
                failed_login_attempts=0,
                is_deleted=False,
            )
            session.add(user)
            safe_commit(session)

            # 立即验证哈希
            if verify_password(u["password"], new_hash):
                print(f"  [OK] {u['username']} 创建成功（哈希已验证）")
                created += 1
            else:
                print(f"  [FAIL] {u['username']} 创建后哈希验证失败！")
                session.rollback()
                continue

        print(f"\n完成: 新建 {created} 个, 重置密码 {updated} 个, 已正确 {verified} 个")

        # 最终验证：重新查询所有用户
        print("\n--- 最终验证：所有用户状态 ---")
        all_users = session.query(UserEntity).filter(
            UserEntity.is_deleted == False
        ).all()
        for u in all_users:
            active = "✓" if u.is_active else "✗"
            locked = "LOCKED" if u.is_locked else "ok"
            print(f"  {active} {u.username:20s} role={u.role:6s} locked={locked}")

    except Exception as e:
        session.rollback()
        print(f"\n错误: {e}")
        import traceback
        traceback.print_exc()
    finally:
        session.close()


if __name__ == "__main__":
    main()