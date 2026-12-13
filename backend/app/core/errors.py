"""错误码与业务异常定义，由全局异常处理器统一转换成错误响应。

错误码为大写下划线字符串，新增必须先登记到 Agent.md 第 4.5 节，再在代码中使用。
"""

from enum import StrEnum
from typing import Any


class ErrorCode(StrEnum):
    """已登记的业务错误码，字符串值即响应中的 `error.code`。"""

    AUTH_REQUIRED = "AUTH_REQUIRED"
    AUTH_INVALID = "AUTH_INVALID"
    FORBIDDEN = "FORBIDDEN"
    ACCOUNT_DISABLED = "ACCOUNT_DISABLED"
    ORIGIN_NOT_ALLOWED = "ORIGIN_NOT_ALLOWED"
    RESOURCE_NOT_FOUND = "RESOURCE_NOT_FOUND"
    METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"
    CONFLICT = "CONFLICT"
    RUN_IN_PROGRESS = "RUN_IN_PROGRESS"
    USERNAME_TAKEN = "USERNAME_TAKEN"
    PAYLOAD_TOO_LARGE = "PAYLOAD_TOO_LARGE"
    VALIDATION_FAILED = "VALIDATION_FAILED"
    INVALID_TITLE = "INVALID_TITLE"
    RATE_LIMITED = "RATE_LIMITED"
    LLM_RATE_LIMITED = "LLM_RATE_LIMITED"
    LLM_UNAVAILABLE = "LLM_UNAVAILABLE"
    LLM_TIMEOUT = "LLM_TIMEOUT"
    LLM_CONFIG_ERROR = "LLM_CONFIG_ERROR"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    INVALID_IMAGE = "INVALID_IMAGE"
    WRONG_ENDPOINT = "WRONG_ENDPOINT"
    NOT_DIRECT_MEDIA = "NOT_DIRECT_MEDIA"
    MEDIA_TOO_LARGE = "MEDIA_TOO_LARGE"
    MEDIA_TYPE_UNSUPPORTED = "MEDIA_TYPE_UNSUPPORTED"
    VIDEO_TOO_LONG = "VIDEO_TOO_LONG"
    URL_FORBIDDEN = "URL_FORBIDDEN"
    FACE_NOT_FOUND = "FACE_NOT_FOUND"
    CASE_ALREADY_EXISTS = "CASE_ALREADY_EXISTS"
    CASE_NOT_READY = "CASE_NOT_READY"
    ALGORITHM_UNAVAILABLE = "ALGORITHM_UNAVAILABLE"
    ALGORITHM_TIMEOUT = "ALGORITHM_TIMEOUT"


class AppError(Exception):
    """业务异常，由全局异常处理器统一转换为错误响应。"""

    def __init__(
        self,
        status_code: int,
        code: ErrorCode,
        message: str,
        *,
        details: Any = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details
        self.headers = headers
