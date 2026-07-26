"""
直接执行3轮测试验证（不依赖HTTP服务）
直接调用服务层和数据库层，避免后台进程不稳定问题
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.database import get_database, session_scope
from data.entities.user_entity import UserEntity
from services.verification_service import VerificationService
from utils.logger import get_logger

logger = get_logger(__name__)


def main():
    # 获取数据库
    db = get_database()
    db.create_all()

    with session_scope() as session:
        # 查找测试用户
        user = session.query(UserEntity).filter(
            UserEntity.username == "testverifier",
            UserEntity.is_deleted == False
        ).first()

        if not user:
            print("❌ 测试用户不存在，请先注册")
            return

        user_id = user.user_id
        print(f"✅ 测试用户: {user.username} (ID: {user_id})")

        # 创建验证服务
        service = VerificationService(session)

        # ============ 第1轮测试 ============
        print("\n" + "=" * 60)
        print(" 第1轮：基础功能验证 ")
        print("=" * 60)
        results_r1 = service.run_round1(user_id)
        for r in results_r1:
            status = "✅" if r["status"] == "pass" else "❌" if r["status"] == "fail" else "⚠️"
            print(f"  {status} {r['test_name']}: {r['status']}")
            if r.get("issues_found"):
                print(f"     问题: {r['issues_found']}")
            if r.get("fix_description"):
                print(f"     修复: {r['fix_description']}")

        passed_r1 = sum(1 for r in results_r1 if r["status"] == "pass")
        print(f"  --- 第1轮: {passed_r1}/{len(results_r1)} 通过 ---")

        # ============ 第2轮测试 ============
        print("\n" + "=" * 60)
        print(" 第2轮：草稿与保存机制验证 ")
        print("=" * 60)
        results_r2 = service.run_round2(user_id)
        for r in results_r2:
            status = "✅" if r["status"] == "pass" else "❌" if r["status"] == "fail" else "⚠️"
            print(f"  {status} {r['test_name']}: {r['status']}")
            if r.get("issues_found"):
                print(f"     问题: {r['issues_found']}")
            if r.get("fix_description"):
                print(f"     修复: {r['fix_description']}")

        passed_r2 = sum(1 for r in results_r2 if r["status"] == "pass")
        print(f"  --- 第2轮: {passed_r2}/{len(results_r2)} 通过 ---")

        # ============ 第3轮测试 ============
        print("\n" + "=" * 60)
        print(" 第3轮：稳定性与边界验证 ")
        print("=" * 60)
        results_r3 = service.run_round3(user_id)
        for r in results_r3:
            status = "✅" if r["status"] == "pass" else "❌" if r["status"] == "fail" else "⚠️"
            print(f"  {status} {r['test_name']}: {r['status']}")
            if r.get("issues_found"):
                print(f"     问题: {r['issues_found']}")
            if r.get("fix_description"):
                print(f"     修复: {r['fix_description']}")

        passed_r3 = sum(1 for r in results_r3 if r["status"] == "pass")
        print(f"  --- 第3轮: {passed_r3}/{len(results_r3)} 通过 ---")

        # ============ 汇总 ============
        all_results = results_r1 + results_r2 + results_r3
        total = len(all_results)
        passed = sum(1 for r in all_results if r["status"] == "pass")
        failed = sum(1 for r in all_results if r["status"] == "fail")
        blocked = sum(1 for r in all_results if r["status"] == "blocked")

        print("\n" + "=" * 60)
        print(" 测试汇总 ")
        print("=" * 60)
        print(f"  总测试数: {total}")
        print(f"  通过: {passed}")
        print(f"  失败: {failed}")
        print(f"  阻塞: {blocked}")
        print(f"  通过率: {(passed / total * 100):.1f}%")

        # ============ 生成测试报告 ============
        print("\n" + "=" * 60)
        print(" 生成测试报告 ")
        print("=" * 60)
        report = service.generate_test_report(user_id)
        filepath = service.save_report_to_file(report)
        print(f"  报告已保存: {filepath}")

        # ============ 创建测试账号 ============
        print("\n" + "=" * 60)
        print(" 创建测试账号 ")
        print("=" * 60)
        accounts = service.create_test_accounts()
        for acc in accounts:
            status_icon = "✅" if acc["status"] == "created" else "📋" if acc["status"] == "already_exists" else "❌"
            print(f"  {status_icon} {acc['status']}: {acc['username']}")
            if acc["status"] == "created":
                print(f"     密码: {acc.get('password', 'N/A')}")
                print(f"     邮箱: {acc.get('email', 'N/A')}")
                print(f"     角色: {acc.get('role', 'N/A')}")

        print("\n" + "=" * 60)
        print(" 全部完成！ ")
        print("=" * 60)


if __name__ == "__main__":
    main()