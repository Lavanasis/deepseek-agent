"""健康检查路由：供部署探活，返回服务状态与环境名，无需登录。"""

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.schemas.common import DataResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=DataResponse[dict[str, str]])
def health(
    settings: Settings = Depends(get_settings),
) -> DataResponse[dict[str, str]]:
    return DataResponse[dict[str, str]](data={"status": "ok", "env": settings.app_env})
