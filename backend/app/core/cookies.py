"""会话 Cookie 的写入与清除：统一 HttpOnly / SameSite / Secure 等属性。"""

from fastapi import Response

from app.core.config import Settings


def apply_auth_cookies(
    response: Response,
    settings: Settings,
    session_token: str,
    max_age: int,
) -> None:
    """登录/注册成功后下发会话 Cookie。"""
    response.set_cookie(
        key=settings.session_cookie_name,
        value=session_token,
        max_age=max_age,
        path="/",
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )


def clear_auth_cookies(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        secure=settings.cookie_secure,
        samesite="lax",
    )
