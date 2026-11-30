"""E2E 冒烟测试用户与基础数据（幂等）

用法：
    python scripts/seed_e2e_user.py

依赖环境变量 DATABASE_URL（默认使用项目默认库）。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.logger import get_logger  # noqa: E402

logger = get_logger(__name__)

E2E_USERNAME = "e2e_user"
E2E_PASSWORD = "E2ePass123"


def main() -> int:
    import data.entities  # noqa: F401  确保全部模型注册
    from data.database import get_database
    from data.repositories.user_repository import UserRepository

    db = get_database()
    db.create_all()

    session = db.get_session()
    try:
        from data.entities.user_entity import UserEntity

        repo = UserRepository(session)
        existing = (
            session.query(UserEntity)
            .filter(UserEntity.username == E2E_USERNAME)
            .first()
        )
        if existing:
            logger.info(f"E2E 用户已存在: {E2E_USERNAME}")
            return 0

        user = repo.create(
            username=E2E_USERNAME,
            password=E2E_PASSWORD,
            nickname="E2E Tester",
            role="admin",
        )
        logger.info(f"E2E 用户已创建: {user.username} ({user.user_id})")
        return 0
    finally:
        session.close()


if __name__ == "__main__":
    raise SystemExit(main())
