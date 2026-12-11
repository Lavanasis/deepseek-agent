from fastapi import APIRouter, Depends, Request, Response, status

from app.core.config import Settings, get_settings
from app.core.cookies import (
    apply_auth_cookies,
    clear_auth_cookies,
)
from app.core.errors import AppError, ErrorCode
from app.core.rate_limit import InMemoryRateLimiter
from app.core.security import hash_password, verify_password
from app.core.sessions import SessionManager
from app.deps.auth import (
    client_ip,
    get_current_user,
    verify_origin,
)
from app.deps.providers import (
    get_rate_limiter,
    get_session_manager,
    get_user_repository,
)
from app.repositories.sessions import SessionRecord
from app.repositories.users import User, UserRepository
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    SessionOut,
    UserOut,
)
from app.schemas.common import ApiResponse, ok

router = APIRouter(prefix="/auth", tags=["auth"])

LOGIN_LIMIT = 5
LOGIN_WINDOW_SECONDS = 300
REGISTER_LIMIT = 3
REGISTER_WINDOW_SECONDS = 600


def _session_out(user: User, record: SessionRecord) -> SessionOut:
    return SessionOut(
        user=UserOut(
            id=user.id,
            username=user.username,
            display_name=user.display_name,
            role=user.role,
        ),
        expires_at=record.expires_at,
    )


def _ensure_not_rate_limited(
    limiter: InMemoryRateLimiter,
    key: str,
    *,
    limit: int,
    window_seconds: int,
) -> None:
    retry_after = limiter.hit(key, limit=limit, window_seconds=window_seconds)
    if retry_after is not None:
        raise AppError(
            429,
            ErrorCode.RATE_LIMITED,
            "操作过于频繁，请稍后再试",
            headers={"Retry-After": str(retry_after)},
        )


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[SessionOut],
    dependencies=[Depends(verify_origin)],
)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    manager: SessionManager = Depends(get_session_manager),
    users: UserRepository = Depends(get_user_repository),
    limiter: InMemoryRateLimiter = Depends(get_rate_limiter),
    ip: str = Depends(client_ip),
) -> ApiResponse[SessionOut]:
    _ensure_not_rate_limited(
        limiter,
        f"register:{ip}",
        limit=REGISTER_LIMIT,
        window_seconds=REGISTER_WINDOW_SECONDS,
    )

    try:
        user = users.create(
            username=payload.username,
            display_name=payload.display_name,
            password_hash=hash_password(payload.password),
            role="user",
        )
    except ValueError as exc:
        raise AppError(409, ErrorCode.USERNAME_TAKEN, "该用户名已被注册") from exc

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
    response.headers["Cache-Control"] = "no-store"
    return ok(_session_out(user, record))


@router.post(
    "/login",
    response_model=ApiResponse[SessionOut],
    dependencies=[Depends(verify_origin)],
)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    manager: SessionManager = Depends(get_session_manager),
    users: UserRepository = Depends(get_user_repository),
    limiter: InMemoryRateLimiter = Depends(get_rate_limiter),
    ip: str = Depends(client_ip),
) -> ApiResponse[SessionOut]:
    username = payload.username.strip()
    _ensure_not_rate_limited(
        limiter,
        f"login:{ip}:{username.lower()}",
        limit=LOGIN_LIMIT,
        window_seconds=LOGIN_WINDOW_SECONDS,
    )

    user = users.get_by_username(username)
    if user is None or not verify_password(payload.password, user.password_hash):
        raise AppError(
            401,
            ErrorCode.AUTH_INVALID_CREDENTIALS,
            "账号或密码错误",
        )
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
    response.headers["Cache-Control"] = "no-store"
    return ok(_session_out(user, record))


@router.post(
    "/logout",
    response_model=ApiResponse[None],
    dependencies=[Depends(verify_origin)],
)
def logout(
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    manager: SessionManager = Depends(get_session_manager),
) -> ApiResponse[None]:
    manager.revoke(request.cookies.get(settings.session_cookie_name))
    clear_auth_cookies(response, settings)
    response.headers["Cache-Control"] = "no-store"
    return ok(None, "已退出登录")


@router.get("/session", response_model=ApiResponse[SessionOut])
def read_session(
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
) -> ApiResponse[SessionOut]:
    record: SessionRecord = request.state.session
    response.headers["Cache-Control"] = "no-store"
    return ok(_session_out(user, record))
