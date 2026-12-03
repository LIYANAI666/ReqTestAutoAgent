"""Prompt 治理测试：YAML 覆盖、版本号、异常回退"""
import yaml

from integrations.llm.prompts import PromptManager


def test_builtin_templates_registered():
    manager = PromptManager(enabled=False)
    names = manager.list_templates()
    # 断言代码真实引用的模板都在（不用魔法数字，避免删模板时测试假失败）
    required = {
        "requirement_analysis",
        "requirement_summary",
        "testcase_generation",
        "bug_similarity_search",
        "bug_analysis",
        "equivalence_class_generation",
        "scenario_test_generation",
    }
    assert required <= set(names)
    assert all(manager.get_version(name) == 1 for name in names)
    assert all(manager.get_source(name) == "builtin" for name in names)


def test_yaml_overrides_builtin(tmp_path):
    path = tmp_path / "prompts.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "requirement_analysis": {
                    "version": 7,
                    "template": "自定义需求分析：{requirement_text}",
                }
            },
            allow_unicode=True,
        ),
        encoding="utf-8",
    )

    manager = PromptManager(prompts_file=str(path), enabled=True)

    assert (
        manager.get_template("requirement_analysis", requirement_text="登录")
        == "自定义需求分析：登录"
    )
    assert manager.get_version("requirement_analysis") == 7
    assert manager.get_source("requirement_analysis") == "yaml"


def test_missing_file_falls_back(tmp_path):
    manager = PromptManager(prompts_file=str(tmp_path / "missing.yaml"), enabled=True)
    assert manager.exists("requirement_analysis")
    assert manager.get_source("requirement_analysis") == "builtin"


def test_invalid_entry_is_skipped(tmp_path):
    path = tmp_path / "prompts.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "requirement_analysis": {"version": 3, "template": "   "},
                "requirement_summary": {"version": 2, "template": "摘要：{requirement_text}"},
            },
            allow_unicode=True,
        ),
        encoding="utf-8",
    )

    manager = PromptManager(prompts_file=str(path), enabled=True)

    assert manager.get_source("requirement_analysis") == "builtin"
    assert manager.get_source("requirement_summary") == "yaml"
    assert manager.get_version("requirement_summary") == 2


def test_broken_yaml_falls_back(tmp_path):
    path = tmp_path / "prompts.yaml"
    path.write_text("requirement_analysis: [unclosed", encoding="utf-8")

    manager = PromptManager(prompts_file=str(path), enabled=True)

    assert manager.get_source("requirement_analysis") == "builtin"
    assert manager.exists("requirement_analysis")


def test_disabled_ignores_file(tmp_path):
    path = tmp_path / "prompts.yaml"
    path.write_text(
        yaml.safe_dump({"requirement_analysis": {"version": 9, "template": "覆盖版"}}),
        encoding="utf-8",
    )

    manager = PromptManager(prompts_file=str(path), enabled=False)

    assert manager.get_source("requirement_analysis") == "builtin"
    assert manager.get_version("requirement_analysis") == 1


def test_repository_prompts_yaml_stays_in_sync():
    """config/prompts.yaml 必须与内置模板一致，防止导出文件漂移"""
    builtin = PromptManager(enabled=False)
    loaded = PromptManager(enabled=True)

    for name in builtin.list_templates():
        assert loaded.get_source(name) == "yaml", f"{name} 未从 YAML 加载"
        assert loaded.get(name).template == builtin.get(name).template, f"{name} 内容不一致"
