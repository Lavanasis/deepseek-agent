from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")

SUCCESS_CODE = 0
SUCCESS_MESSAGE = "success"


class ApiResponse(BaseModel, Generic[T]):
    """所有 HTTP 接口的统一响应结构：{code, message, data}。"""

    code: int
    message: str
    data: T | None = None


def ok(data: T, message: str = SUCCESS_MESSAGE) -> ApiResponse[T]:
    """构造成功响应；无业务数据时传 None。"""
    return ApiResponse(code=SUCCESS_CODE, message=message, data=data)
