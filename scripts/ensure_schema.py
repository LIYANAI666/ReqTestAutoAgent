"""手动对齐库结构：给已有表补上 ORM 里新增、库里缺失的列。

用途：线上/本地老库出现 ``no such column``，或迁移版本对不上（alembic_version 为空、
迁移从初始版本重放失败）时，直接补齐结构，不重建、不动数据。

用法：
    .venv310\\Scripts\\python.exe scripts\\ensure_schema.py
    .venv310\\Scripts\\python.exe scripts\\ensure_schema.py sqlite:///data/xxx.db

退出码：0 = 已对齐（含「本来就一致」），1 = 执行异常。
"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from data.schema import sync_missing_columns  # noqa: E402


def main() -> int:
    url = sys.argv[1] if len(sys.argv) > 1 else "sqlite:///data/reqtestagent.db"
    print(f"目标库：{url}")
    try:
        applied = sync_missing_columns(url)
    except Exception as exc:  # noqa: BLE001
        print(f"对齐失败：{type(exc).__name__}: {exc}")
        return 1

    if not applied:
        print("结构已与 ORM 一致，无需改动")
        return 0

    print(f"已补齐 {len(applied)} 列：")
    for item in applied:
        print(f"  + {item}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
