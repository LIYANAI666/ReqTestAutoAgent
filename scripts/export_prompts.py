"""把内置 Prompt 模板导出为 config/prompts.yaml（含版本号）。

用法:
    .\\.venv310\\Scripts\\python.exe scripts\\export_prompts.py

导出的内容与内置模板完全一致，加载后行为不变；
后续调优只改 YAML 并提升对应 version 即可，PROMPTS_ENABLED=false 可回退内置模板。
"""
import sys
from pathlib import Path

import yaml

# 允许以脚本方式直接运行（python scripts/export_prompts.py）
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from integrations.llm.prompts import PROJECT_ROOT, PromptManager  # noqa: E402


def main() -> None:
    manager = PromptManager(enabled=False)
    data = {}
    for name in sorted(manager.list_templates()):
        template = manager.get(name)
        data[name] = {
            "version": manager.get_version(name),
            "input_variables": list(template.input_variables),
            "template": template.template,
        }

    target = PROJECT_ROOT / "config" / "prompts.yaml"
    header = (
        "# Prompt 模板库（由 scripts/export_prompts.py 生成）\n"
        "# 调整文案后请提升对应 version；PROMPTS_ENABLED=false 可回退内置模板\n\n"
    )
    target.write_text(
        header + yaml.safe_dump(data, allow_unicode=True, sort_keys=True),
        encoding="utf-8",
    )
    print(f"已导出 {len(data)} 个模板 -> {target}")


if __name__ == "__main__":
    main()
