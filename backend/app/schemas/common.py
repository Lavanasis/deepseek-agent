"""统一响应信封：成功只允许 `data` / `meta`，失败只允许 `error`。

单资源用 `DataResponse`，列表用 `PagedResponse`（分页信息固定放在 `meta`），
无返回数据的动作接口用 `NullDataResponse`，删除类接口直接返回 204 空响应。
"""

from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

T = TypeVar("T")


class EnvelopeModel(BaseModel):
    """响应模型基类：字段对前端统一输出 camelCase。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class DataResponse(EnvelopeModel, Generic[T]):
    """单资源 / 同步动作成功响应。"""

    data: T


class NullDataResponse(EnvelopeModel):
    """无业务数据的同步动作成功响应：`{"data": null}`。"""

    data: None = None


class PageMeta(EnvelopeModel):
    """列表分页元信息，`next_cursor` 为 `null` 表示没有更多数据。"""

    next_cursor: str | None = None


class PagedResponse(EnvelopeModel, Generic[T]):
    """列表响应：`data` 为数组，分页信息放 `meta`。"""

    data: list[T]
    meta: PageMeta
