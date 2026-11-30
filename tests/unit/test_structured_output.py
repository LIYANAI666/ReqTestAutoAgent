"""结构化输出工具测试：JSON 提取、模型校验与修复重试"""
from typing import List

from pydantic import BaseModel, Field, RootModel

from utils.structured_output import extract_json, generate_with_repair, parse_model


class Item(BaseModel):
    title: str = Field(min_length=1)


class ItemList(RootModel[List[Item]]):
    pass


def test_extract_json_plain():
    assert extract_json('{"a": 1}') == {"a": 1}


def test_extract_json_fenced():
    raw = '```json\n[{"title": "登录"}]\n```'
    assert extract_json(raw) == [{"title": "登录"}]


def test_extract_json_with_surrounding_text():
    raw = '分析结果如下：\n[{"title": "登录"}]\n以上。'
    assert extract_json(raw) == [{"title": "登录"}]


def test_parse_model_valid_and_invalid():
    assert parse_model('[{"title": "ok"}]', ItemList).root[0].title == "ok"
    assert parse_model('[{"priority": "P1"}]', ItemList) is None
    assert parse_model("不是 JSON", ItemList) is None


def test_generate_repaired_after_invalid_json():
    calls = []
    outputs = iter(["这不是JSON", '[{"title": "登录成功"}]'])

    def fake_generate(prompt: str) -> str:
        calls.append(prompt)
        return next(outputs)

    result, metrics = generate_with_repair(fake_generate, "生成用例", ItemList)

    assert result is not None
    assert result.root[0].title == "登录成功"
    assert metrics["attempts"] == 2
    assert metrics["repaired"] is True
    assert "错误原因" in calls[1]


def test_generate_repaired_after_schema_failure():
    outputs = iter(['[{"priority": "P1"}]', '[{"title": "修复后"}]'])
    result, metrics = generate_with_repair(lambda _: next(outputs), "生成用例", ItemList)

    assert result is not None
    assert result.root[0].title == "修复后"
    assert metrics["attempts"] == 2


def test_generate_returns_none_when_repair_fails():
    result, metrics = generate_with_repair(lambda _: "bad output", "生成用例", ItemList)

    assert result is None
    assert metrics["attempts"] == 2
    assert metrics["repaired"] is True
    assert metrics["error"]


def test_generate_no_repair_when_disabled():
    result, metrics = generate_with_repair(
        lambda _: "bad output", "生成用例", ItemList, max_repair=0
    )

    assert result is None
    assert metrics["attempts"] == 1
    assert metrics["repaired"] is False
