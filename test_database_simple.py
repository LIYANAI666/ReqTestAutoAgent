"""
简化的数据库功能测试脚本
直接使用SQLAlchemy，绕过ChromaDB依赖
"""
import sys
import os

# 添加项目路径到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# 直接使用SQLAlchemy创建引擎和会话
DATABASE_URL = "sqlite:///data/test_agent.db"

# 创建引擎
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

# 创建会话工厂
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_session():
    """获取数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# 导入实体和枚举
from data.entities.testcase_entity import (
    Base,
    TestCaseEntity,
    TestSuiteEntity,
    TestRunEntity,
    TestExecutionEntity,
    TestCaseAuditEntity
)
from data.repositories.testcase_repository import (
    TestCaseRepository,
    TestSuiteRepository,
    TestRunRepository,
    TestExecutionRepository
)
from core.models.base import TestCaseType, TestMethod, Priority, TestCaseStatus


def test_database_connection():
    """测试数据库连接"""
    print("=== 测试数据库连接 ===")
    try:
        print(f"数据库URL: {DATABASE_URL}")
        # 创建所有表
        Base.metadata.create_all(bind=engine)
        print("数据库表创建成功!")
        return True
    except Exception as e:
        print(f"数据库连接失败: {e}")
        return False


def test_create_test_case(session):
    """测试创建测试用例"""
    print("\n=== 测试创建测试用例 ===")
    try:
        repo = TestCaseRepository(session)
        
        # 创建测试用例
        case = TestCaseEntity(
            test_id="TC-TEST001",
            title="用户登录功能测试",
            description="测试用户登录功能的正常和异常场景",
            test_type=TestCaseType.UI_TEST,
            test_method=TestMethod.EQUIVALENCE_CLASS,
            project_id="PROJ-001",
            module="用户管理",
            priority=Priority.P0,
            status=TestCaseStatus.DRAFT,
            preconditions=["系统已启动", "数据库连接正常"],
            steps=["打开登录页面", "输入用户名", "输入密码", "点击登录按钮"],
            expected_result="成功登录系统",
            author="test_user",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        
        result = repo.create(case)
        session.commit()
        print(f"创建测试用例成功: {result.test_id} - {result.title}")
        return result.id
    except Exception as e:
        print(f"创建测试用例失败: {e}")
        session.rollback()
        return None


def test_query_test_case(session, case_id):
    """测试查询测试用例"""
    print("\n=== 测试查询测试用例 ===")
    try:
        repo = TestCaseRepository(session)
        
        # 根据ID查询
        case = repo.get_by_id(case_id)
        if case:
            print(f"查询成功: {case.test_id} - {case.title}")
            print(f"测试类型: {case.test_type.value}")
            print(f"优先级: {case.priority.value}")
            print(f"状态: {case.status.value}")
        
        # 根据test_id查询
        case_by_test_id = repo.get_by_test_id("TC-TEST001")
        if case_by_test_id:
            print(f"根据test_id查询成功: {case_by_test_id.title}")
        
        # 获取所有用例
        all_cases = repo.get_all()
        print(f"测试用例总数: {len(all_cases)}")
        
        return True
    except Exception as e:
        print(f"查询测试用例失败: {e}")
        return False


def test_update_test_case(session, case_id):
    """测试更新测试用例"""
    print("\n=== 测试更新测试用例 ===")
    try:
        repo = TestCaseRepository(session)
        
        case = repo.get_by_id(case_id)
        if case:
            case.title = "用户登录功能测试（更新）"
            case.status = TestCaseStatus.REVIEWED
            case.reviewer = "reviewer_user"
            case.updated_at = datetime.now()
            
            updated = repo.update(case)
            session.commit()
            print(f"更新测试用例成功: {updated.test_id} - {updated.title}")
            print(f"更新后的状态: {updated.status.value}")
            return True
        return False
    except Exception as e:
        print(f"更新测试用例失败: {e}")
        session.rollback()
        return False


def test_test_case_stats(session):
    """测试统计功能"""
    print("\n=== 测试统计功能 ===")
    try:
        repo = TestCaseRepository(session)
        
        stats_by_type = repo.get_stats_by_type()
        print(f"按类型统计: {stats_by_type}")
        
        stats_by_priority = repo.get_stats_by_priority()
        print(f"按优先级统计: {stats_by_priority}")
        
        return True
    except Exception as e:
        print(f"统计功能测试失败: {e}")
        return False


def test_create_test_suite(session):
    """测试创建测试套件"""
    print("\n=== 测试创建测试套件 ===")
    try:
        repo = TestSuiteRepository(session)
        
        suite = TestSuiteEntity(
            suite_id="TS-TEST001",
            name="用户管理测试套件",
            description="包含用户登录、注册、注销等测试用例",
            project_id="PROJ-001",
            module="用户管理",
            test_type=TestCaseType.UI_TEST,
            environment="test",
            author="test_user",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        
        result = repo.create(suite)
        session.commit()
        print(f"创建测试套件成功: {result.suite_id} - {result.name}")
        return result.id
    except Exception as e:
        print(f"创建测试套件失败: {e}")
        session.rollback()
        return None


def test_create_test_run(session):
    """测试创建测试运行"""
    print("\n=== 测试创建测试运行 ===")
    try:
        repo = TestRunRepository(session)
        
        run = TestRunEntity(
            run_id="TR-TEST001",
            suite_id="TS-TEST001",
            environment="test",
            executor="test_user",
            created_at=datetime.now()
        )
        
        result = repo.create(run)
        session.commit()
        print(f"创建测试运行成功: {result.run_id}")
        return result.id
    except Exception as e:
        print(f"创建测试运行失败: {e}")
        session.rollback()
        return None


def test_create_execution(session):
    """测试创建执行记录"""
    print("\n=== 测试创建执行记录 ===")
    try:
        repo = TestExecutionRepository(session)
        
        execution = TestExecutionEntity(
            execution_id="TE-000001",
            test_id="TC-TEST001",
            run_id="TR-TEST001",
            status="passed",
            actual_result="成功登录系统",
            execution_time=2.5,
            executor="test_user",
            executed_at=datetime.now()
        )
        
        result = repo.create(execution)
        session.commit()
        print(f"创建执行记录成功: {result.execution_id}")
        return result.id
    except Exception as e:
        print(f"创建执行记录失败: {e}")
        session.rollback()
        return None


def main():
    """主测试函数"""
    print("=" * 60)
    print("数据库功能测试脚本")
    print("=" * 60)
    
    # 测试数据库连接
    if not test_database_connection():
        return
    
    # 获取会话
    session = next(get_session())
    
    try:
        # 测试创建测试用例
        case_id = test_create_test_case(session)
        
        if case_id:
            # 测试查询
            test_query_test_case(session, case_id)
            
            # 测试更新
            test_update_test_case(session, case_id)
            
            # 测试统计
            test_test_case_stats(session)
        
        # 测试创建测试套件
        test_create_test_suite(session)
        
        # 测试创建测试运行
        test_create_test_run(session)
        
        # 测试创建执行记录
        test_create_execution(session)
        
        print("\n" + "=" * 60)
        print("所有测试完成!")
        print("=" * 60)
        
    finally:
        session.close()


if __name__ == "__main__":
    main()