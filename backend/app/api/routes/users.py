"""用户路由：注册即创建用户，并同时建立登录会话。"""

from fastapi import APIRouter, Depends, Request, Response, status

from app.core.config import Settings, get_settings
from app.core.cookies import apply_auth_cookies
from app.core.errors import AppError, ErrorCode
from app.core.rate_limit import InMemoryRateLimiter, enforce_rate_limit
from app.core.security import hash_password
from app.core.sessions import SessionManager
from app.deps.auth import client_ip, verify_origin
from app.deps.providers import (
    get_rate_limiter,
    get_session_manager,
    get_user_repository,
)
from app.repositories.users import UserRepository
from app.schemas.auth import RegisterRequest, SessionOut
from app.schemas.common import DataResponse

router = APIRouter(prefix="/users", tags=["users"])

REGISTER_LIMIT = 3
REGISTER_WINDOW_SECONDS = 600


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=DataResponse[SessionOut],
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
) -> DataResponse[SessionOut]:
    enforce_rate_limit(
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
    response.headers["Location"] = f"{settings.api_prefix}/users/{user.id}"
    response.headers["Cache-Control"] = "no-store"
    return DataResponse[SessionOut](data=SessionOut.from_session(user, record))
