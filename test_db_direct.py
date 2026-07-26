"""
直接测试数据库实体，完全绕过项目导入链
"""
import sys
import os

# 添加项目路径到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 必须先设置环境变量，防止chromadb导入失败
os.environ["CHROMA_DB_DISABLE_INDEXING"] = "true"

from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, JSON, Enum, Boolean, Float, ForeignKey
from sqlalchemy.orm import sessionmaker, relationship, declarative_base
import json

# 创建基类
Base = declarative_base()

# 定义枚举类型
TestCaseType = Enum(
    "UI测试", "接口测试", "单元测试", "集成测试", "系统测试",
    "端到端测试", "回归测试", "性能测试", "安全测试",
    "兼容性测试", "冒烟测试", "可用性测试", "探索性测试", 
    name="testcasetype"
)

TestMethod = Enum(
    "等价类划分", "边界值分析", "因果图", "错误推测",
    "场景法", "正交试验", "状态转换", "决策表", "路径覆盖",
    name="testmethod"
)

Priority = Enum("P0", "P1", "P2", "P3", name="priority")

TestCaseStatus = Enum("草稿", "待评审", "已评审", "待执行", "执行中", "已完成", name="testcasestatus")

Status = Enum("草稿", "待执行", "执行中", "已完成", "失败", "阻塞", name="status")


# 定义实体类（简化版）
class TestCaseEntity(Base):
    __tablename__ = "test_cases"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    test_id = Column(String(50), unique=True, index=True, nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text)
    test_type = Column(TestCaseType, nullable=False)
    test_method = Column(TestMethod, nullable=False)
    requirement_id = Column(String(50))
    project_id = Column(String(50), index=True)
    module = Column(String(100), index=True)
    priority = Column(Priority, nullable=False)
    status = Column(TestCaseStatus, nullable=False)
    preconditions = Column(JSON)
    steps = Column(JSON)
    postconditions = Column(JSON)
    test_data = Column(JSON)
    expected_result = Column(Text)
    actual_result = Column(Text)
    is_automated = Column(Boolean, default=False)
    automation_type = Column(String(50))
    automation_code = Column(Text)
    author = Column(String(50))
    reviewer = Column(String(50))
    tags = Column(JSON)
    version = Column(Integer, default=1)
    needs_update = Column(Boolean, default=False)
    deleted_at = Column(DateTime)
    created_at = Column(DateTime)
    updated_at = Column(DateTime)
    
    def to_dict(self):
        result = {c.name: getattr(self, c.name) for c in self.__table__.columns}
        for key in ['test_type', 'test_method', 'priority', 'status']:
            if result.get(key):
                result[key] = result[key].value
        return result


class TestSuiteEntity(Base):
    __tablename__ = "test_suites"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    suite_id = Column(String(50), unique=True, index=True, nullable=False)
    name = Column(String(200), nullable=False)
    description = Column(Text)
    project_id = Column(String(50), index=True)
    module = Column(String(100), index=True)
    test_type = Column(TestCaseType)
    environment = Column(String(50))
    timeout = Column(Integer)
    author = Column(String(50))
    deleted_at = Column(DateTime)
    created_at = Column(DateTime)
    updated_at = Column(DateTime)
    
    def to_dict(self):
        result = {c.name: getattr(self, c.name) for c in self.__table__.columns}
        if result.get('test_type'):
            result['test_type'] = result['test_type'].value
        return result


class TestRunEntity(Base):
    __tablename__ = "test_runs"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(50), unique=True, index=True, nullable=False)
    suite_id = Column(String(50), ForeignKey("test_suites.suite_id"))
    environment = Column(String(50))
    status = Column(Status, nullable=False)
    executor = Column(String(50))
    started_at = Column(DateTime)
    completed_at = Column(DateTime)
    created_at = Column(DateTime)
    
    def to_dict(self):
        result = {c.name: getattr(self, c.name) for c in self.__table__.columns}
        if result.get('status'):
            result['status'] = result['status'].value
        return result


class TestExecutionEntity(Base):
    __tablename__ = "test_executions"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    execution_id = Column(String(50), unique=True, index=True, nullable=False)
    test_id = Column(String(50), ForeignKey("test_cases.test_id"))
    run_id = Column(String(50), ForeignKey("test_runs.run_id"))
    status = Column(String(20), nullable=False)
    actual_result = Column(Text)
    error_message = Column(Text)
    screenshot_path = Column(String(500))
    execution_time = Column(Float)
    executor = Column(String(50))
    executed_at = Column(DateTime)
    
    def to_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


# 创建数据库连接
DATABASE_URL = "sqlite:///data/test_agent.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def test_database_connection():
    """测试数据库连接"""
    print("=== 测试数据库连接 ===")
    try:
        print(f"数据库URL: {DATABASE_URL}")
        Base.metadata.create_all(bind=engine)
        print("数据库表创建成功!")
        return True
    except Exception as e:
        print(f"数据库连接失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_create_test_case(session):
    """测试创建测试用例"""
    print("\n=== 测试创建测试用例 ===")
    try:
        case = TestCaseEntity(
            test_id="TC-TEST001",
            title="用户登录功能测试",
            description="测试用户登录功能的正常和异常场景",
            test_type=TestCaseType("UI测试"),
            test_method=TestMethod("等价类划分"),
            project_id="PROJ-001",
            module="用户管理",
            priority=Priority("P0"),
            status=TestCaseStatus("草稿"),
            preconditions=["系统已启动", "数据库连接正常"],
            steps=["打开登录页面", "输入用户名", "输入密码", "点击登录按钮"],
            expected_result="成功登录系统",
            author="test_user",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        
        session.add(case)
        session.commit()
        session.refresh(case)
        print(f"创建测试用例成功: {case.test_id} - {case.title}")
        return case.id
    except Exception as e:
        print(f"创建测试用例失败: {e}")
        import traceback
        traceback.print_exc()
        session.rollback()
        return None


def test_query_test_case(session, case_id):
    """测试查询测试用例"""
    print("\n=== 测试查询测试用例 ===")
    try:
        case = session.query(TestCaseEntity).filter_by(id=case_id).first()
        if case:
            print(f"查询成功: {case.test_id} - {case.title}")
            print(f"测试类型: {case.test_type.value}")
            print(f"优先级: {case.priority.value}")
            print(f"状态: {case.status.value}")
        
        case_by_test_id = session.query(TestCaseEntity).filter_by(test_id="TC-TEST001").first()
        if case_by_test_id:
            print(f"根据test_id查询成功: {case_by_test_id.title}")
        
        all_cases = session.query(TestCaseEntity).all()
        print(f"测试用例总数: {len(all_cases)}")
        
        return True
    except Exception as e:
        print(f"查询测试用例失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_update_test_case(session, case_id):
    """测试更新测试用例"""
    print("\n=== 测试更新测试用例 ===")
    try:
        case = session.query(TestCaseEntity).filter_by(id=case_id).first()
        if case:
            case.title = "用户登录功能测试（更新）"
            case.status = TestCaseStatus("已评审")
            case.reviewer = "reviewer_user"
            case.updated_at = datetime.now()
            
            session.commit()
            print(f"更新测试用例成功: {case.test_id} - {case.title}")
            print(f"更新后的状态: {case.status.value}")
            return True
        return False
    except Exception as e:
        print(f"更新测试用例失败: {e}")
        import traceback
        traceback.print_exc()
        session.rollback()
        return False


def test_create_test_suite(session):
    """测试创建测试套件"""
    print("\n=== 测试创建测试套件 ===")
    try:
        suite = TestSuiteEntity(
            suite_id="TS-TEST001",
            name="用户管理测试套件",
            description="包含用户登录、注册、注销等测试用例",
            project_id="PROJ-001",
            module="用户管理",
            test_type=TestCaseType("UI测试"),
            environment="test",
            author="test_user",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        
        session.add(suite)
        session.commit()
        session.refresh(suite)
        print(f"创建测试套件成功: {suite.suite_id} - {suite.name}")
        return suite.id
    except Exception as e:
        print(f"创建测试套件失败: {e}")
        import traceback
        traceback.print_exc()
        session.rollback()
        return None


def test_create_test_run(session):
    """测试创建测试运行"""
    print("\n=== 测试创建测试运行 ===")
    try:
        run = TestRunEntity(
            run_id="TR-TEST001",
            suite_id="TS-TEST001",
            environment="test",
            status=Status("待执行"),
            executor="test_user",
            created_at=datetime.now()
        )
        
        session.add(run)
        session.commit()
        session.refresh(run)
        print(f"创建测试运行成功: {run.run_id}")
        return run.id
    except Exception as e:
        print(f"创建测试运行失败: {e}")
        import traceback
        traceback.print_exc()
        session.rollback()
        return None


def test_create_execution(session):
    """测试创建执行记录"""
    print("\n=== 测试创建执行记录 ===")
    try:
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
        
        session.add(execution)
        session.commit()
        session.refresh(execution)
        print(f"创建执行记录成功: {execution.execution_id}")
        return execution.id
    except Exception as e:
        print(f"创建执行记录失败: {e}")
        import traceback
        traceback.print_exc()
        session.rollback()
        return None


def main():
    """主测试函数"""
    print("=" * 60)
    print("数据库功能测试脚本")
    print("=" * 60)
    
    if not test_database_connection():
        return
    
    session = next(get_session())
    
    try:
        case_id = test_create_test_case(session)
        
        if case_id:
            test_query_test_case(session, case_id)
            test_update_test_case(session, case_id)
        
        test_create_test_suite(session)
        test_create_test_run(session)
        test_create_execution(session)
        
        print("\n" + "=" * 60)
        print("所有测试完成!")
        print("=" * 60)
        
    finally:
        session.close()


if __name__ == "__main__":
    main()