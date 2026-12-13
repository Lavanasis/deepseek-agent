"""应用入口：创建 FastAPI 实例，注册中间件/异常处理/路由，并执行启动初始化。"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.router import api_router
from app.core.config import Settings, get_settings
from app.core.errors import AppError, ErrorCode
from app.core.middleware import RequestIDMiddleware
from app.db.seed import seed_users
from app.jobs.runtime import init_runtime
from app.services.chat_maintenance import (
    converge_stale_messages,
    purge_old_chat_runs,
)

logger = logging.getLogger("app")

CORS_METHODS = ["GET", "POST", "PATCH", "DELETE", "OPTIONS"]
CORS_HEADERS = ["Content-Type", "X-Request-ID", "Idempotency-Key"]

HTTP_ERROR_RESPONSES = {
    400: (ErrorCode.VALIDATION_FAILED, "请求不合法"),
    401: (ErrorCode.AUTH_REQUIRED, "请先登录"),
    403: (ErrorCode.FORBIDDEN, "无权访问该资源"),
    404: (ErrorCode.RESOURCE_NOT_FOUND, "请求的资源不存在"),
    405: (ErrorCode.METHOD_NOT_ALLOWED, "请求方法不被允许"),
    409: (ErrorCode.CONFLICT, "资源冲突"),
    413: (ErrorCode.PAYLOAD_TOO_LARGE, "请求体过大"),
    422: (ErrorCode.VALIDATION_FAILED, "请求参数不合法"),
    429: (ErrorCode.RATE_LIMITED, "操作过于频繁，请稍后再试"),
    500: (ErrorCode.INTERNAL_ERROR, "服务内部错误"),
}


def _error_body(
    code: ErrorCode,
    message: str,
    details: object = None,
) -> dict[str, object]:
    """统一失败响应：顶层只有 `error`，内含 code / message / details。"""
    payload: dict[str, object] = {"code": code.value, "message": message}
    if details is not None:
        payload["details"] = details
    return {"error": payload}


def _field_path(loc: tuple) -> str:
    """把 pydantic 的 loc 转成可读字段路径，JSON 解析失败统一归到 body。"""
    parts = [str(part) for part in loc]
    if parts and parts[0] in {"body", "query", "path", "header", "cookie"}:
        parts = parts[1:]
    field = ".".join(part for part in parts if not part.isdigit())
    return field or "body"


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(exc.code, exc.message, exc.details),
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = [
            {
                "field": _field_path(error.get("loc", ())),
                "message": error.get("msg", "参数不合法"),
            }
            for error in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content=_error_body(
                ErrorCode.VALIDATION_FAILED,
                "请求参数不合法",
                {"errors": details},
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        code, message = HTTP_ERROR_RESPONSES.get(
            exc.status_code,
            (
                ErrorCode.INTERNAL_ERROR
                if exc.status_code >= 500
                else ErrorCode.VALIDATION_FAILED,
                str(exc.detail),
            ),
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(code, message),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("未处理的异常: %s", exc)
        return JSONResponse(
            status_code=500,
            content=_error_body(ErrorCode.INTERNAL_ERROR, "服务内部错误"),
        )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    # 仅开发环境补齐演示账号，避免生产环境出现已知默认密码的管理员
    if settings.app_env == "dev":
        seed_users()
    # 启动清理：收敛崩溃遗留消息，并清理过期 chat_runs
    try:
        converge_stale_messages(settings)
        purge_old_chat_runs(settings)
    except Exception:
        logger.exception("启动清理对话数据失败")

    runtime = init_runtime(settings)
    runtime.start()
    try:
        yield
    finally:
        await runtime.stop()


def create_app() -> FastAPI:
    settings: Settings = get_settings()
    is_prod = settings.app_env == "prod"

    app = FastAPI(
        title="人脸伪造检测助手 API",
        version="1.0.0",
        lifespan=lifespan,
        docs_url=None if is_prod else "/docs",
        redoc_url=None,
        openapi_url=None if is_prod else "/openapi.json",
    )

    app.add_middleware(RequestIDMiddleware)
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=CORS_METHODS,
            allow_headers=CORS_HEADERS,
            expose_headers=["X-Request-ID", "Location", "Retry-After"],
            max_age=600,
        )

    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.api_prefix)
    return app


app = create_app()
