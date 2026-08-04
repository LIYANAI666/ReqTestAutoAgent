"""
排序逻辑大数据量验证脚本
测试 test_id 升序排序的稳定性、正确性和性能
"""
import sys
import os
import time
import random
import string
import statistics

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.database import get_database
from data.entities.testcase_entity import TestCaseEntity
from sqlalchemy import and_
from utils.logger import get_logger

logger = get_logger(__name__)


def generate_test_id(prefix: str, num: int, width: int = 6) -> str:
    """生成测试用例ID，如 LIB-000001"""
    return f"{prefix}-{num:0{width}d}"


def generate_title(prefix: str, num: int) -> str:
    """生成测试用例标题"""
    return f"排序测试用例_{prefix}_{num}"


def main():
    print("=" * 60)
    print("  排序逻辑大数据量验证")
    print("=" * 60)

    db = get_database()
    db.create_all()
    session = db.get_session()

    TEST_USER = "U-BENCHMARK"
    TOTAL_CASES = 1000

    # ============================================================
    # 1. 清理旧数据 + 生成测试数据
    # ============================================================
    print(f"\n[1/5] 生成 {TOTAL_CASES} 条测试数据...")
    t0 = time.time()

    # 清理旧数据
    session.query(TestCaseEntity).filter(
        TestCaseEntity.user_id == TEST_USER
    ).delete()
    session.commit()

    # 生成多种格式的 test_id，模拟真实场景的混合排序
    test_ids = []

    # 使用 UNIQ 前缀避免与已有数据冲突
    # 格式1: BENCH-LIB-000001 ~ BENCH-LIB-000500
    for i in range(1, 501):
        test_ids.append(generate_test_id("BENCH-LIB", i))

    # 格式2: BENCH-TC-0001 ~ BENCH-TC-0300 (不同前缀)
    for i in range(1, 301):
        test_ids.append(generate_test_id("BENCH-TC", i, width=4))

    # 格式3: BENCH-func-001 ~ BENCH-func-200 (小写前缀)
    for i in range(1, 201):
        test_ids.append(generate_test_id("BENCH-func", i, width=3))

    # 打乱顺序插入，模拟真实写入的无序性
    random.shuffle(test_ids)

    # 批量插入
    batch_size = 100
    for batch_start in range(0, TOTAL_CASES, batch_size):
        batch = test_ids[batch_start:batch_start + batch_size]
        for tid in batch:
            case = TestCaseEntity(
                test_id=tid,
                title=f"排序测试_{tid}",
                test_type="功能测试",
                test_method="等价类划分",
                priority="P2",
                status="generated",
                user_id=TEST_USER,
                project_id="benchmark",
                expected_result="通过",
                version=1,
            )
            session.add(case)
        session.commit()
        print(f"  已插入 {min(batch_start + batch_size, TOTAL_CASES)}/{TOTAL_CASES}")

    insert_time = time.time() - t0
    print(f"  插入耗时: {insert_time:.2f}s")

    # ============================================================
    # 2. 排序正确性验证
    # ============================================================
    print(f"\n[2/5] 排序正确性验证...")

    # 2.1 全量排序
    t0 = time.time()
    all_cases = (
        session.query(TestCaseEntity)
        .filter(and_(
            TestCaseEntity.user_id == TEST_USER,
            TestCaseEntity.is_deleted == False
        ))
        .order_by(TestCaseEntity.test_id.asc())
        .all()
    )
    query_time = time.time() - t0
    all_ids = [c.test_id for c in all_cases]

    # 验证排序结果与 Python sorted 一致
    expected_sorted = sorted(all_ids)
    is_correct = all_ids == expected_sorted
    print(f"  全量查询: {len(all_cases)} 条, 耗时 {query_time:.3f}s")
    print(f"  排序正确: {'PASS' if is_correct else 'FAIL'}")

    if not is_correct:
        # 找出差异
        for i, (a, b) in enumerate(zip(all_ids, expected_sorted)):
            if a != b:
                print(f"  差异位置 {i}: DB={a}, Expected={b}")
                # 打印前后各5条
                start = max(0, i - 5)
                end = min(len(all_ids), i + 6)
                print(f"  上下文 [{start}:{end}]:")
                for j in range(start, end):
                    mark = " <--" if j == i else ""
                    print(f"    DB[{j}]={all_ids[j]}{mark}")
                break

    # 2.2 验证首尾
    print(f"  首条: {all_ids[0]}")
    print(f"  末条: {all_ids[-1]}")
    print(f"  前10条: {all_ids[:10]}")
    print(f"  后10条: {all_ids[-10:]}")

    # ============================================================
    # 3. 分页排序一致性验证
    # ============================================================
    print(f"\n[3/5] 分页排序一致性验证...")

    PAGE_SIZE = 50
    total_pages = (TOTAL_CASES + PAGE_SIZE - 1) // PAGE_SIZE

    paginated_ids = []
    page_times = []

    for page in range(1, total_pages + 1):
        offset = (page - 1) * PAGE_SIZE
        t0 = time.time()
        page_cases = (
            session.query(TestCaseEntity)
            .filter(and_(
                TestCaseEntity.user_id == TEST_USER,
                TestCaseEntity.is_deleted == False
            ))
            .order_by(TestCaseEntity.test_id.asc())
            .offset(offset)
            .limit(PAGE_SIZE)
            .all()
        )
        page_times.append(time.time() - t0)
        paginated_ids.extend([c.test_id for c in page_cases])

    # 分页结果应该与全量结果一致
    paged_correct = paginated_ids == all_ids
    avg_page_time = statistics.mean(page_times)
    max_page_time = max(page_times)

    print(f"  分页总数: {len(paginated_ids)} 条")
    print(f"  分页一致: {'PASS' if paged_correct else 'FAIL'}")
    print(f"  平均每页耗时: {avg_page_time:.4f}s")
    print(f"  最大单页耗时: {max_page_time:.4f}s")
    print(f"  总页数: {total_pages}")

    # ============================================================
    # 4. 边界情况验证
    # ============================================================
    print(f"\n[4/5] 边界情况验证...")

    edge_results = []

    # 4.1 空结果集
    t0 = time.time()
    empty = (
        session.query(TestCaseEntity)
        .filter(and_(
            TestCaseEntity.user_id == "NONEXISTENT",
            TestCaseEntity.is_deleted == False
        ))
        .order_by(TestCaseEntity.test_id.asc())
        .all()
    )
    edge_results.append(("空结果集", len(empty) == 0, time.time() - t0))

    # 4.2 单条结果
    t0 = time.time()
    single = (
        session.query(TestCaseEntity)
        .filter(and_(
            TestCaseEntity.user_id == TEST_USER,
            TestCaseEntity.is_deleted == False,
            TestCaseEntity.test_id == "BENCH-LIB-000001"
        ))
        .order_by(TestCaseEntity.test_id.asc())
        .all()
    )
    edge_results.append(("单条结果", len(single) == 1 and single[0].test_id == "BENCH-LIB-000001", time.time() - t0))

    # 4.3 超大 offset（超出范围）
    t0 = time.time()
    over = (
        session.query(TestCaseEntity)
        .filter(and_(
            TestCaseEntity.user_id == TEST_USER,
            TestCaseEntity.is_deleted == False
        ))
        .order_by(TestCaseEntity.test_id.asc())
        .offset(TOTAL_CASES + 100)
        .limit(10)
        .all()
    )
    edge_results.append(("超大offset", len(over) == 0, time.time() - t0))

    # 4.4 混合格式排序确定性
    mixed = ["A-001", "a-001", "A-002", "B-001", "AA-001", "Z-999"]
    # SQLite 默认按字节值排序，大写字母在小写字母前
    mixed_sorted = sorted(mixed)
    print(f"  混合格式排序: {mixed} -> {mixed_sorted}")
    print(f"  说明: SQLite 按 ASCII 字节值排序，大写字母(65-90) < 小写字母(97-122)")

    for name, passed, elapsed in edge_results:
        status = "PASS" if passed else "FAIL"
        print(f"  {name}: {status} ({elapsed:.4f}s)")

    # ============================================================
    # 5. 性能统计
    # ============================================================
    print(f"\n[5/5] 性能统计...")

    # 多次查询取平均
    query_times = []
    for _ in range(5):
        t0 = time.time()
        session.query(TestCaseEntity).filter(
            and_(
                TestCaseEntity.user_id == TEST_USER,
                TestCaseEntity.is_deleted == False
            )
        ).order_by(TestCaseEntity.test_id.asc()).limit(100).all()
        query_times.append(time.time() - t0)

    avg_q = statistics.mean(query_times)
    min_q = min(query_times)
    max_q = max(query_times)

    print(f"  100条查询 (5次): avg={avg_q:.4f}s, min={min_q:.4f}s, max={max_q:.4f}s")
    print(f"  {TOTAL_CASES}条全量查询: {query_time:.3f}s")

    # 索引检查
    from sqlalchemy import inspect
    inspector = inspect(db.engine)
    indexes = inspector.get_indexes("test_cases")
    test_id_indexed = any("test_id" in idx.get("column_names", []) for idx in indexes)
    print(f"  test_id 有索引: {'是' if test_id_indexed else '否 (建议添加)'}")

    # ============================================================
    # 清理
    # ============================================================
    print(f"\n清理测试数据...")
    session.query(TestCaseEntity).filter(
        TestCaseEntity.user_id == TEST_USER
    ).delete()
    session.commit()
    session.close()

    print(f"\n{'=' * 60}")
    print(f"  验证完成!")
    print(f"  数据量: {TOTAL_CASES} 条")
    print(f"  排序正确性: {'PASS' if is_correct else 'FAIL'}")
    print(f"  分页一致性: {'PASS' if paged_correct else 'FAIL'}")
    print(f"  边界情况: {sum(1 for _, p, _ in edge_results if p)}/{len(edge_results)} PASS")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()