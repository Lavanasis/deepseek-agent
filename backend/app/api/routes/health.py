from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.schemas.common import ApiResponse, ok

router = APIRouter(tags=["health"])


@router.get("/health", response_model=ApiResponse[dict[str, str]])
def health(settings: Settings = Depends(get_settings)) -> ApiResponse[dict[str, str]]:
    return ok({"status": "ok", "env": settings.app_env})

