"""鉴权依赖：解析 Cookie 得到当前用户（含会话续期），并提供来源校验与客户端 IP。"""

from urllib.parse import urlparse

from fastapi import Depends, Request, Response
from sqlmodel import Session

from app.core.config import Settings, get_settings
from app.core.cookies import apply_auth_cookies
from app.core.errors import AppError, ErrorCode
from app.core.sessions import SessionManager
from app.db.session import get_engine
from app.deps.providers import get_session_manager, get_user_repository
from app.repositories.postgres.sessions import PostgresSessionStore
from app.repositories.users import User, UserRepository


def client_ip(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> str:
    """默认取 TCP 对端地址；仅在明确部署于可信反代后时信任 X-Forwarded-For。"""
    if settings.trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def verify_origin(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    """校验非安全请求的来源，防 CSRF。开发环境允许缺失 Origin。"""
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    if request.headers.get("sec-fetch-site", "").lower() == "cross-site":
        raise AppError(403, ErrorCode.ORIGIN_NOT_ALLOWED, "跨站请求被拒绝")

    origin = request.headers.get("origin")
    if not origin:
        referer = request.headers.get("referer")
        if referer:
            parsed = urlparse(referer)
            if parsed.scheme and parsed.netloc:
                origin = f"{parsed.scheme}://{parsed.netloc}"

    if not origin:
        if settings.app_env == "dev":
            return
        raise AppError(403, ErrorCode.ORIGIN_NOT_ALLOWED, "缺少请求来源")

    if origin not in settings.allowed_origins:
        raise AppError(403, ErrorCode.ORIGIN_NOT_ALLOWED, "请求来源不被允许")


def _revoke_session(token: str | None) -> None:
    """独立事务吊销会话：请求级事务会因随后抛出的异常回滚，必须单独提交。"""
    if not token:
        return
    with Session(get_engine()) as session:
        SessionManager(get_settings(), PostgresSessionStore(session)).revoke(token)
        session.commit()


def get_current_user(
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    manager: SessionManager = Depends(get_session_manager),
    users: UserRepository = Depends(get_user_repository),
) -> User:
    token = request.cookies.get(settings.session_cookie_name)
    touched = manager.touch(token)
    if touched is None:
        raise AppError(401, ErrorCode.AUTH_REQUIRED, "请先登录")
    current, refreshed = touched

    user = users.get_by_id(current.user_id)
    if user is None or not user.enabled:
        _revoke_session(token)
        raise AppError(401, ErrorCode.AUTH_REQUIRED, "登录状态已失效，请重新登录")

    request.state.session = current
    request.state.session_token = token
    if refreshed:
        apply_auth_cookies(
            response,
            settings,
            token,
            manager.cookie_max_age(current),
        )
    return user
