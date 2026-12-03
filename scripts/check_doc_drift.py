#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""校验文档与源码是否发生漂移。

三类检查
--------
1. **基线新鲜度**：`docs/_baseline.json` 的统计值是否等于当前源码实测值。
   源码改了但没跑 ``gen_project_facts.py --write`` → 失败。
2. **生成区块未被手改**：文档中 ``<!-- BEGIN GENERATED:* -->`` 区块内容
   是否仍等于生成器应当产出的内容（防止有人绕过脚本直接改数字）。
3. **路径真实存在**：文档中以反引号标注的仓库内路径必须真实存在
   （防止再次出现 ``backend/`` 这类"文档里有、代码里没有"的描述）。
   故意举例的路径可在同一行加 ``<!-- drift-ignore -->`` 豁免。

用法
----
    python scripts/check_doc_drift.py
    python scripts/check_doc_drift.py --verbose

退出码 0 表示无漂移，1 表示存在漂移，供 CI 门禁使用。
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from gen_project_facts import (  # noqa: E402
    BASELINE_PATH,
    collect,
    render_facts_table,
    render_topdirs,
    render_tree,
    _read,
)

# 参与「生成区块」校验的文档
DOCS_TO_SCAN = [
    ROOT / "README.md",
    ROOT / "PROJECT_STRUCTURE.md",
    ROOT / "docs" / "IMPLEMENTATION_STATUS.md",
]

# 参与「路径存在性」校验的文档。
# 只约束结构类文档：IMPLEMENTATION_STATUS 是滚动证据表，天然包含
# 已删除文件、API 路由、i18n 键等非路径内容，纳入校验只会产生噪声。
DOCS_TO_CHECK_PATHS = [
    ROOT / "README.md",
    ROOT / "PROJECT_STRUCTURE.md",
]

# 生成区块 → 生成器对应渲染函数
GENERATED_BLOCKS = {
    "facts": render_facts_table,
    "tree": render_tree,
    "topdirs": render_topdirs,
}

CODE_SPAN = re.compile(r"`([^`\n]+)`")
PATH_LIKE = re.compile(r"^[A-Za-z0-9_\-./]+$")
PATH_SUFFIX = (".py", ".md", ".json", ".yaml", ".yml", ".toml", ".ps1",
               ".sh", ".vue", ".ts", ".js", ".css", ".html", ".ini", ".cfg")
IGNORE_MARK = "drift-ignore"


def check_baseline(facts: dict, problems: list[str]) -> None:
    if not BASELINE_PATH.exists():
        problems.append(
            f"{BASELINE_PATH.name} 缺失：若为浅克隆/CI 检出，请确认 docs/ 已入库"
            "（.gitignore 不应忽略 docs/）；否则运行 gen_project_facts.py --write"
        )
        return
    saved = json.loads(_read(BASELINE_PATH))
    keys = [
        ("python_modules", "Python 模块数"),
        ("api_route_modules", "API 路由模块数"),
        ("api_endpoints", "API 端点数"),
        ("db_tables", "数据表数"),
        ("migrations", "迁移版本数"),
        ("graph_nodes", "LangGraph 节点数"),
        ("frontend_views", "前端页面数"),
        ("frontend_routes", "前端路由条目数"),
        ("test_cases", "测试函数数"),
    ]
    for key, label in keys:
        if saved.get(key) != facts.get(key):
            problems.append(
                f"基线过期：{label} 记录为 {saved.get(key)}，源码实为 {facts.get(key)}"
            )


def check_generated_blocks(doc: Path, facts: dict, problems: list[str]) -> None:
    if not doc.exists():
        return
    text = _read(doc)
    for name, renderer in GENERATED_BLOCKS.items():
        pattern = re.compile(
            r"<!-- BEGIN GENERATED:%s -->(.*?)<!-- END GENERATED:%s -->" % (name, name), re.S
        )
        match = pattern.search(text)
        if not match:
            continue
        actual = match.group(1).strip("\n")
        expected = renderer(facts)
        if actual != expected:
            problems.append(
                f"{doc.name} 的 GENERATED:{name} 区块与生成结果不一致（被手改过？）"
            )


def _looks_like_path(token: str) -> bool:
    if not token or len(token) > 120:
        return False
    if any(ch in token for ch in "*?<>{}|:=\"'()$ `"):
        return False
    if not PATH_LIKE.match(token):
        return False
    # API 路由（/auth/login）、i18n 键（login./profile.）、相对引用（./x）
    if token.startswith(("/", "./", "../")):
        return False
    if "./" in token or token.endswith("."):
        return False
    if token.startswith(("http", "//")):
        return False
    if "/" not in token and not token.endswith(PATH_SUFFIX):
        return False
    # 纯文件名（如 main.py）不校验，避免与真实路径混淆
    if "/" not in token:
        return False
    return True


def check_paths(doc: Path, problems: list[str]) -> int:
    """校验文档中反引号路径是否存在，返回检查条数。"""
    if not doc.exists():
        return 0
    checked = 0
    for lineno, line in enumerate(_read(doc).splitlines(), 1):
        if IGNORE_MARK in line:
            continue
        for token in CODE_SPAN.findall(line):
            token = token.strip()
            if not _looks_like_path(token):
                continue
            rel = token.lstrip("/").rstrip("/")
            target = ROOT / rel.replace("\\", "/")
            checked += 1
            if not target.exists():
                problems.append(f"{doc.name}:{lineno} 引用的路径不存在 → {token}")
    return checked


def main() -> int:
    verbose = "--verbose" in sys.argv
    facts = collect()
    problems: list[str] = []

    check_baseline(facts, problems)

    checked_paths = 0
    for doc in DOCS_TO_SCAN:
        check_generated_blocks(doc, facts, problems)
    for doc in DOCS_TO_CHECK_PATHS:
        checked_paths += check_paths(doc, problems)

    if problems:
        print("[x] 检测到文档漂移：\n", file=sys.stderr)
        for item in problems:
            print(f"  - {item}", file=sys.stderr)
        print(
            "\n修复：python scripts/gen_project_facts.py --write"
            "（统计与区块）或按提示修正文档中的路径。",
            file=sys.stderr,
        )
        return 1

    print(f"[ok] 未发现漂移（校验文档 {len(DOCS_TO_SCAN)} 份、路径 {checked_paths} 处）")
    if verbose:
        print(render_facts_table(facts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
