#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""从源码实测生成项目事实基线。

用途
----
文档里所有"可验证的事实"（模块数、端点数、表数、图节点数、页面数、测试数）
都应由本脚本统计，禁止在文档中手写。输出的 ``docs/_baseline.json`` 是唯一
事实源，文档中 ``<!-- BEGIN GENERATED:facts -->`` 区块由本脚本渲染。

用法
----
    python scripts/gen_project_facts.py            # 打印当前事实并校验文档区块
    python scripts/gen_project_facts.py --write    # 写入 docs/_baseline.json 并刷新文档区块

在 CI 中由 ``scripts/check_doc_drift.py`` 调用，源码变化但文档未更新时构建失败。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASELINE_PATH = ROOT / "docs" / "_baseline.json"

# 生成的运行产物/依赖目录，统计时一律排除
EXCLUDE_DIRS = {
    ".venv310",
    ".venv",
    ".git",
    "__pycache__",
    "node_modules",
    "htmlcov",
    "frontend-dist",
    "dist",
    "SOURCE_EXTRACT",
    "logs",
    "exports",
    "screenshots",
    "notebook",
    "temp",
}

# 参与"项目结构"呈现的一级目录（顺序即文档顺序）
TOP_LEVEL_DIRS = [
    "api",
    "services",
    "data",
    "orchestrator",
    "agents",
    "integrations",
    "core",
    "config",
    "utils",
    "migrations",
    "tests",
    "tools",
    "deploy",
    "scripts",
    "frontend",
]


def _iter_files(path: Path, suffix: str):
    """递归产出指定后缀的文件，跳过排除目录。"""
    for item in path.rglob(f"*{suffix}"):
        if any(part in EXCLUDE_DIRS for part in item.parts):
            continue
        if item.is_file():
            yield item


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def count_python_modules() -> int:
    return len(list(_iter_files(ROOT, ".py")))


def count_api_surface() -> tuple[int, int]:
    """返回 (路由模块数, 端点数)。"""
    routes_dir = ROOT / "api" / "routes"
    modules = [p for p in routes_dir.glob("*.py") if p.name != "__init__.py"]
    pattern = re.compile(r"@router\.(get|post|put|delete|patch)\(")
    endpoints = sum(len(pattern.findall(_read(p))) for p in modules)
    return len(modules), endpoints


def count_tables() -> int:
    pattern = re.compile(r"__tablename__\s*=")
    files = list(_iter_files(ROOT / "data" / "entities", ".py"))
    return sum(len(pattern.findall(_read(p))) for p in files)


def count_migrations() -> int:
    versions = ROOT / "migrations" / "versions"
    return len([p for p in versions.glob("*.py") if not p.name.startswith("__")])


def count_graph_nodes() -> tuple[int, list[str]]:
    """从 graph.py 的 add_node 调用解析真实注册的节点。"""
    graph_file = ROOT / "orchestrator" / "graph" / "graph.py"
    names = re.findall(r'add_node\(\s*"([^"]+)"', _read(graph_file))
    return len(names), names


def count_frontend() -> tuple[int, int]:
    """返回 (页面组件数, 路由条目数)。"""
    views = list((ROOT / "frontend" / "src" / "views").glob("*.vue"))
    routes_file = ROOT / "frontend" / "src" / "router" / "routes.ts"
    # 只统计带 component 的路由，避免把重定向/分组算进去
    blocks = re.findall(r"\{\s*path:[^}]*?component:[^}]*?\}", _read(routes_file), re.S)
    return len(views), len(blocks)


def count_tests() -> tuple[int, int]:
    """返回 (测试文件数, 测试函数数)。"""
    files = list(_iter_files(ROOT / "tests", ".py"))
    files = [p for p in files if p.name != "__init__.py"]
    cases = sum(len(re.findall(r"^\s*(?:async )?def test_", _read(p), re.M)) for p in files)
    return len(files), cases


# 目录树中不呈现的运行产物
TREE_SKIP_SUFFIX = (".pyc", ".db", ".db-shm", ".db-wal", ".log", ".json", ".coverage")
MAX_TREE_FILES = 4  # 每个目录最多直列的文件数，超出折叠为 "...(+N 个文件)"
# 目录树中不呈现的生成目录
TREE_SKIP_NAMES = {
    "node_modules", "dist", "frontend-dist", "playwright-report", "test-results",
    "htmlcov", ".pytest_cache", ".mypy_cache", "__pycache__",
}


def _tree_children(path: Path) -> list[str]:
    """列出一级子项：目录全部保留，文件只列前若干个。"""
    dirs: list[str] = []
    files: list[str] = []
    for p in sorted(path.iterdir(), key=lambda x: (not x.is_dir(), x.name)):
        if p.name in TREE_SKIP_NAMES or p.name.startswith("."):
            continue
        if p.is_dir():
            dirs.append(p.name + "/")
        elif not p.name.endswith(TREE_SKIP_SUFFIX):
            files.append(p.name)
    hidden = len(files) - MAX_TREE_FILES
    shown = files[:MAX_TREE_FILES]
    if hidden > 0:
        shown.append(f"…(+{hidden} 个文件)")
    return dirs + shown


def top_level_tree() -> list[dict]:
    """生成一级目录 + 其直接子项的简述结构。"""
    tree: list[dict] = []
    for name in TOP_LEVEL_DIRS:
        path = ROOT / name
        if not path.is_dir():
            continue
        tree.append({"name": name, "children": _tree_children(path)})
    return tree


def collect() -> dict:
    route_modules, endpoints = count_api_surface()
    graph_nodes, graph_node_names = count_graph_nodes()
    views, routes = count_frontend()
    test_files, test_cases = count_tests()
    return {
        "generated_by": "scripts/gen_project_facts.py",
        "python_modules": count_python_modules(),
        "api_route_modules": route_modules,
        "api_endpoints": endpoints,
        "db_tables": count_tables(),
        "migrations": count_migrations(),
        "graph_nodes": graph_nodes,
        "graph_node_names": graph_node_names,
        "frontend_views": views,
        "frontend_routes": routes,
        "test_files": test_files,
        "test_cases": test_cases,
        "top_level": top_level_tree(),
    }


def render_facts_table(facts: dict) -> str:
    """渲染文档中的事实表（区块内容，不含标记）。"""
    rows = [
        ("Python 模块数", facts["python_modules"], "排除 .venv / node_modules / __pycache__"),
        ("API 路由模块", facts["api_route_modules"], "`api/routes/*.py`"),
        ("API 端点数", facts["api_endpoints"], "`@router.get/post/put/delete/patch`"),
        ("数据表数量", facts["db_tables"], "`data/entities/*.py` 的 `__tablename__`"),
        ("Alembic 迁移版本", facts["migrations"], "`migrations/versions/*.py`"),
        ("LangGraph 节点数", facts["graph_nodes"], "`orchestrator/graph/graph.py` 的 `add_node`"),
        ("前端页面组件", facts["frontend_views"], "`frontend/src/views/*.vue`"),
        ("前端路由条目", facts["frontend_routes"], "`routes.ts` 中带 component 的项"),
        ("后端测试文件", facts["test_files"], "`tests/**/*.py`"),
        ("后端测试函数", facts["test_cases"], "`def test_*` 计数"),
    ]
    lines = ["| 指标 | 实测值 | 口径 |", "|---|---|---|"]
    lines += [f"| {name} | {value} | {how} |" for name, value, how in rows]
    return "\n".join(lines)


def render_tree(facts: dict) -> str:
    """渲染一级目录树（供 PROJECT_STRUCTURE.md 使用）。"""
    lines = ["ReqTestAutoAgent/"]
    for idx, node in enumerate(facts["top_level"]):
        last = idx == len(facts["top_level"]) - 1
        branch = "└── " if last else "├── "
        lines.append(f"{branch}{node['name']}/")
        prefix = "    " if last else "│   "
        for cidx, child in enumerate(node["children"]):
            clast = cidx == len(node["children"]) - 1
            lines.append(f"{prefix}{'└── ' if clast else '├── '}{child}")
    return "\n".join(lines)


def render_topdirs(facts: dict) -> str:
    """渲染一级目录职责表（用于 README，比完整目录树更适合速读）。"""
    notes = {
        "api": "HTTP 接口层：路由、请求/响应模型、鉴权中间件",
        "services": "业务逻辑：用例规划、脑图、执行批次、模型配置",
        "data": "数据访问：ORM 实体、仓储、迁移入口",
        "orchestrator": "LangGraph 工作流建图与节点实现",
        "agents": "8 个 AI Agent（需求解析、用例生成、BUG 关联等）",
        "integrations": "外部集成：LLM 客户端、向量检索",
        "core": "旧领域模型兼容层（新代码勿依赖）",
        "config": "配置与提示词（settings / prompts.yaml）",
        "utils": "工具：结构化输出、SSRF 防护、文档与原型解析",
        "migrations": "Alembic 迁移版本",
        "tests": "后端测试（api / unit / integration / agents / e2e）",
        "tools": "UI 冒烟脚本",
        "deploy": "部署脚本与 systemd 配置",
        "scripts": "运维脚本、事实统计与漂移校验",
        "frontend": "Vue 3 前端（页面 / 路由 / 状态 / i18n）",
    }
    lines = ["| 目录 | 职责 |", "|---|---|"]
    for node in facts["top_level"]:
        name = node["name"]
        lines.append(f"| `{name}/` | {notes.get(name, '—')} |")
    return "\n".join(lines)


def refresh_doc_blocks(facts: dict) -> list[str]:
    """把文档中 GENERATED 区块替换为最新内容，返回被修改的文件。"""
    changed: list[str] = []
    blocks = {
        "facts": render_facts_table,
        "tree": render_tree,
        "topdirs": render_topdirs,
    }
    for doc in [ROOT / "PROJECT_STRUCTURE.md", ROOT / "README.md"]:
        if not doc.exists():
            continue
        text = _read(doc)
        original = text
        for key, renderer in blocks.items():
            pattern = re.compile(
                r"(<!-- BEGIN GENERATED:%s -->).*?(<!-- END GENERATED:%s -->)" % (key, key),
                re.S,
            )
            content = renderer(facts)
            text = pattern.sub(lambda m: f"{m.group(1)}\n{content}\n{m.group(2)}", text)
        if text != original:
            doc.write_text(text, encoding="utf-8")
            changed.append(doc.name)
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description="生成/校验项目事实基线")
    parser.add_argument("--write", action="store_true", help="写入 _baseline.json 并刷新文档区块")
    parser.add_argument("--stdout", action="store_true", help="仅打印事实表")
    args = parser.parse_args()

    facts = collect()

    if args.stdout:
        print(render_facts_table(facts))
        return 0

    if args.write:
        BASELINE_PATH.parent.mkdir(parents=True, exist_ok=True)
        BASELINE_PATH.write_text(
            json.dumps(facts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        changed = refresh_doc_blocks(facts)
        print(f"[ok] 已写入 {BASELINE_PATH.relative_to(ROOT)}")
        if changed:
            print(f"[ok] 已刷新文档区块: {', '.join(changed)}")
        return 0

    print(render_facts_table(facts))
    if not BASELINE_PATH.exists():
        print(f"\n[!] {BASELINE_PATH.name} 不存在，请先运行 --write", file=sys.stderr)
        return 1
    saved = json.loads(_read(BASELINE_PATH))
    diffs = [
        k
        for k in ("python_modules", "api_endpoints", "db_tables", "migrations",
                  "graph_nodes", "frontend_views", "test_cases")
        if saved.get(k) != facts.get(k)
    ]
    if diffs:
        print(f"\n[!] 基线已过期: {', '.join(diffs)}", file=sys.stderr)
        return 1
    print("\n[ok] 事实基线与源码一致")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
