"""用例生成链路的结构化输出模型。"""
from typing import List, Union

from pydantic import BaseModel, ConfigDict, Field, RootModel


class GeneratedCase(BaseModel):
    """单条生成用例；字段宽松以兼容模型偶发返回字符串列表的情况"""

    model_config = ConfigDict(extra="allow")

    title: str = Field(min_length=1, description="用例标题")
    priority: str = Field(default="P1", description="优先级")
    preconditions: Union[List[str], str] = ""
    steps: Union[List[str], str] = ""
    expected_result: str = ""


class CaseList(RootModel[List[GeneratedCase]]):
    """用例数组根模型"""
