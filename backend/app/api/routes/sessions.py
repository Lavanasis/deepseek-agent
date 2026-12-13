"""会话路由：登录即创建会话，读取与登出都作用于当前会话。

按 Agent.md 约定，认证动作落到资源上：`POST /sessions`（201 + Location）、
`GET /sessions/current`、`DELETE /sessions/current`（204）。
"""

from fastapi import APIRouter, Depends, Request, Response, status

from app.core.config import Settings, get_settings
from app.core.cookies import apply_auth_cookies, clear_auth_cookies
from app.core.errors import AppError, ErrorCode
from app.core.rate_limit import InMemoryRateLimiter, enforce_rate_limit
from app.core.security import verify_password
from app.core.sessions import SessionManager
from app.deps.auth import client_ip, get_current_user, verify_origin
from app.deps.providers import (
    get_rate_limiter,
    get_session_manager,
    get_user_repository,
)
from app.repositories.sessions import SessionRecord
from app.repositories.users import User, UserRepository
from app.schemas.auth import LoginRequest, SessionOut
from app.schemas.common import DataResponse

router = APIRouter(prefix="/sessions", tags=["sessions"])

LOGIN_LIMIT = 5
LOGIN_WINDOW_SECONDS = 300


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=DataResponse[SessionOut],
    dependencies=[Depends(verify_origin)],
)
def create_session(
    payload: LoginRequest,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    manager: SessionManager = Depends(get_session_manager),
    users: UserRepository = Depends(get_user_repository),
    limiter: InMemoryRateLimiter = Depends(get_rate_limiter),
    ip: str = Depends(client_ip),
) -> DataResponse[SessionOut]:
    username = payload.username.strip()
    enforce_rate_limit(
        limiter,
        f"login:{ip}:{username.lower()}",
        limit=LOGIN_LIMIT,
        window_seconds=LOGIN_WINDOW_SECONDS,
    )

    user = users.get_by_username(username)
    if user is None or not verify_password(payload.password, user.password_hash):
        raise AppError(401, ErrorCode.AUTH_INVALID, "账号或密码错误")
    if not user.enabled:
        raise AppError(403, ErrorCode.ACCOUNT_DISABLED, "账号已被禁用")

    # 防会话固定：已有会话先作废，再轮换新的 Token
    manager.revoke(request.cookies.get(settings.session_cookie_name))
    token, record = manager.create(
        user.id,
        ip=ip,
        user_agent=request.headers.get("user-agent"),
    )
    apply_auth_cookies(
        response,
        settings,
        token,
        manager.cookie_max_age(record),
    )
    response.headers["Location"] = f"{settings.api_prefix}/sessions/current"
    response.headers["Cache-Control"] = "no-store"
    return DataResponse[SessionOut](data=SessionOut.from_session(user, record))


@router.get("/current", response_model=DataResponse[SessionOut])
def read_current_session(
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
) -> DataResponse[SessionOut]:
    record: SessionRecord = request.state.session
    response.headers["Cache-Control"] = "no-store"
    return DataResponse[SessionOut](data=SessionOut.from_session(user, record))


@router.delete(
    "/current",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    dependencies=[Depends(verify_origin)],
)
def delete_current_session(
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    manager: SessionManager = Depends(get_session_manager),
) -> Response:
    manager.revoke(request.cookies.get(settings.session_cookie_name))
    clear_auth_cookies(response, settings)
    response.headers["Cache-Control"] = "no-store"
    # 直接复用注入的 Response，确保删除 Cookie 的 Set-Cookie 头被保留
    response.status_code = status.HTTP_204_NO_CONTENT
    return response
