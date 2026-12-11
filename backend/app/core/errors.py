from enum import IntEnum
from typing import Any


class ErrorCode(IntEnum):
    """业务错误码。

    0 成功；10xxx 通用/参数；20xxx 认证权限；30xxx 业务规则；50xxx 服务端。
    """

    VALIDATION_ERROR = 10000
    NOT_FOUND = 11001
    METHOD_NOT_ALLOWED = 11002
    AUTH_REQUIRED = 20001
    AUTH_INVALID_CREDENTIALS = 20002
    FORBIDDEN = 20003
    ACCOUNT_DISABLED = 20004
    ORIGIN_NOT_ALLOWED = 20005
    RATE_LIMITED = 20006
    BUSINESS_CONFLICT = 30001
    USERNAME_TAKEN = 30002
    CONVERSATION_NOT_FOUND = 30003
    MESSAGE_NOT_FOUND = 30004
    RUN_IN_PROGRESS = 30005
    LLM_RATE_LIMITED = 30006
    LLM_TIMEOUT = 30007
    LLM_UNAVAILABLE = 30008
    LLM_CONFIG_ERROR = 30009
    INTERNAL_ERROR = 50000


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
