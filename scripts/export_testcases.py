"""
测试用例CSV导出脚本

从MySQL数据库读取测试用例数据，生成符合格式要求的CSV文件。
- 编码：GBK（解决Excel直接打开中文乱码问题）
- 固定表头：用例编号、标题、模块、优先级等标准字段
- JSON字段处理：前置条件/测试步骤/测试数据自动转为可读文本
- 字段转义：正确处理逗号、双引号、换行符等特殊字符

用法：
    python scripts/export_testcases.py                           # 导出所有用例
    python scripts/export_testcases.py --project-id PROJ001      # 按项目过滤
    python scripts/export_testcases.py --user-id 1               # 按用户过滤
    python scripts/export_testcases.py --output ./output.csv     # 指定输出路径
"""

import argparse
import csv
import json
import os
import sys
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, and_
from sqlalchemy.orm import sessionmaker

from config.settings import settings
from data.entities.testcase_entity import TestCaseEntity

# CSV固定表头
CSV_HEADERS = [
    '用例编号', '标题', '模块', '优先级', '测试类型',
    '前置条件', '测试步骤', '测试数据', '预期结果',
    '测试方法', '描述', '状态', '作者', '创建时间', '更新时间'
]


def json_field_to_text(value) -> str:
    """将JSON字段（列表/字典）转换为可读文本"""
    if value is None:
        return ''
    if isinstance(value, str):
        # 已经是字符串，尝试解析为JSON
        try:
            parsed = json.loads(value)
            return json_field_to_text(parsed)
        except (json.JSONDecodeError, TypeError):
            return value
    if isinstance(value, list):
        # 列表：用分号分隔
        return '; '.join(str(item) for item in value if item)
    if isinstance(value, dict):
        # 字典：用key: value格式
        return '; '.join(f'{k}: {v}' for k, v in value.items())
    return str(value)


def escape_csv_field(value) -> str:
    """CSV字段转义：处理逗号、双引号、换行符"""
    if value is None:
        return ''
    s = str(value)
    # 如果包含逗号、双引号或换行符，需要用双引号包裹并转义内部双引号
    if ',' in s or '"' in s or '\n' in s or '\r' in s:
        s = '"' + s.replace('"', '""') + '"'
    return s


def build_row(case: TestCaseEntity) -> list:
    """将数据库实体转换为CSV行数据"""
    return [
        escape_csv_field(case.test_id),
        escape_csv_field(case.title),
        escape_csv_field(case.module or ''),
        escape_csv_field(case.priority.value if case.priority else ''),
        escape_csv_field(case.test_type.value if case.test_type else ''),
        escape_csv_field(json_field_to_text(case.preconditions)),
        escape_csv_field(json_field_to_text(case.steps)),
        escape_csv_field(json_field_to_text(case.test_data)),
        escape_csv_field(case.expected_result or ''),
        escape_csv_field(case.test_method.value if case.test_method else ''),
        escape_csv_field(case.description or ''),
        escape_csv_field(case.status.value if case.status else ''),
        escape_csv_field(case.author or ''),
        escape_csv_field(case.created_at.strftime('%Y-%m-%d %H:%M:%S') if case.created_at else ''),
        escape_csv_field(case.updated_at.strftime('%Y-%m-%d %H:%M:%S') if case.updated_at else ''),
    ]


def export_testcases(
    output_path: str = None,
    project_id: str = None,
    user_id: str = None,
    db_url: str = None
) -> str:
    """
    导出测试用例到CSV文件

    Args:
        output_path: 输出文件路径，默认自动生成
        project_id: 按项目ID过滤
        user_id: 按用户ID过滤
        db_url: 数据库连接URL，默认使用配置中的值

    Returns:
        输出文件的绝对路径
    """
    # 数据库连接
    database_url = db_url or settings.DATABASE_URL
    engine = create_engine(database_url, pool_pre_ping=True)
    Session = sessionmaker(bind=engine)
    session = Session()

    try:
        # 构建查询
        query = session.query(TestCaseEntity).filter(
            TestCaseEntity.is_deleted == False
        )

        if project_id:
            query = query.filter(TestCaseEntity.project_id == project_id)
        if user_id:
            query = query.filter(TestCaseEntity.user_id == user_id)

        # 按创建时间排序
        cases = query.order_by(TestCaseEntity.created_at.asc()).all()

        if not cases:
            print(f"[警告] 未找到符合条件的测试用例")
            return ''

        # 生成输出路径
        if not output_path:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            project_suffix = f'_{project_id}' if project_id else ''
            output_path = os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                'exports',
                f'测试用例{project_suffix}_{timestamp}.csv'
            )

        # 确保输出目录存在
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        # 写入CSV文件（GBK编码）
        with open(output_path, 'w', newline='', encoding='gbk') as f:
            writer = csv.writer(f)
            # 写入表头
            writer.writerow(CSV_HEADERS)
            # 写入数据行
            for case in cases:
                row = build_row(case)
                writer.writerow(row)

        print(f'[成功] 已导出 {len(cases)} 条测试用例')
        print(f'[文件] {os.path.abspath(output_path)}')
        print(f'[编码] GBK（Excel可直接打开，中文不会乱码）')
        return os.path.abspath(output_path)

    except Exception as e:
        print(f'[错误] 导出失败: {str(e)}')
        raise
    finally:
        session.close()


def main():
    parser = argparse.ArgumentParser(
        description='从数据库导出测试用例为CSV文件（GBK编码，Excel兼容）'
    )
    parser.add_argument(
        '--output', '-o',
        type=str,
        default=None,
        help='输出CSV文件路径（默认自动生成到 exports/ 目录）'
    )
    parser.add_argument(
        '--project-id', '-p',
        type=str,
        default=None,
        help='按项目ID过滤'
    )
    parser.add_argument(
        '--user-id', '-u',
        type=str,
        default=None,
        help='按用户ID过滤'
    )
    parser.add_argument(
        '--db-url',
        type=str,
        default=None,
        help='数据库连接URL（默认使用配置文件中的值）'
    )

    args = parser.parse_args()

    try:
        export_testcases(
            output_path=args.output,
            project_id=args.project_id,
            user_id=args.user_id,
            db_url=args.db_url
        )
    except Exception as e:
        print(f'[失败] {str(e)}')
        sys.exit(1)


if __name__ == '__main__':
    main()