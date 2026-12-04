"""通用接口契约；模块字段由领域服务持有，不再为每个模块复制一份模型类。"""
from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PageResult(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int = 1
    size: int = 20


class ActionResult(BaseModel):
    ok: bool
    message: str
    entry: dict[str, Any] | None = None


class EntryPayload(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)
    remark: str | None = None


class ActionPayload(BaseModel):
    action: str
    remark: str | None = None


class SelectionPayload(BaseModel):
    """跨页选择会话：以结论内部 id（也兼容报告编号）描述本次勾选。"""

    project: str | None = None
    ids: list[Any] = Field(default_factory=list)
    report_nos: list[str] = Field(default_factory=list)
    query: dict[str, Any] | None = None
    selection_id: str | None = None


class BatchPayload(BaseModel):
    """批量送审：按实际编号提交同一次选择，可携带已保存的选择会话。"""

    project: str | None = None
    ids: list[Any] = Field(default_factory=list)
    report_nos: list[str] = Field(default_factory=list)
    selection_id: str | None = None
    action: str = "提交确认"
    query: dict[str, Any] | None = None
