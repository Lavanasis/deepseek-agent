"""媒体路由：图片上传、元数据查询与内容读取。"""

from pathlib import Path

from anyio import to_thread
from fastapi import APIRouter, Depends, File, Request, Response, UploadFile, status
from fastapi.responses import FileResponse

from app.core.config import Settings, get_settings
from app.core.errors import AppError, ErrorCode
from app.core.storage import LocalStorage
from app.db.session import get_db_session, session_scope
from app.deps.auth import get_current_user, verify_origin
from app.repositories.media import MediaAsset
from app.repositories.postgres.media import PostgresMediaRepository
from app.repositories.users import User
from app.schemas.common import DataResponse
from app.schemas.media import MediaOut, media_to_out
from app.services.media_service import MediaService

router = APIRouter(prefix="/media", tags=["media"])

NO_STORE_HEADERS = {"Cache-Control": "private, no-store"}


def _storage(settings: Settings) -> LocalStorage:
    return LocalStorage(settings.media_dir, settings.artifact_dir)


def _build_service(session, settings: Settings) -> MediaService:
    return MediaService(
        settings, PostgresMediaRepository(session), _storage(settings)
    )


def _ingest(user_id: str, raw: bytes, settings: Settings) -> MediaAsset:
    with session_scope() as session:
        return _build_service(session, settings).ingest_image(user_id, raw)


@router.post(
    "/images",
    status_code=status.HTTP_201_CREATED,
    response_model=DataResponse[MediaOut],
    dependencies=[Depends(verify_origin)],
)
async def upload_image(
    request: Request,
    response: Response,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> DataResponse[MediaOut]:
    raw = await file.read(settings.max_image_bytes + 1)
    if not raw:
        raise AppError(400, ErrorCode.INVALID_IMAGE, "上传文件为空")
    if len(raw) > settings.max_image_bytes:
        raise AppError(413, ErrorCode.MEDIA_TOO_LARGE, "图片超过大小限制")

    media = await to_thread.run_sync(_ingest, user.id, raw, settings)
    response.headers["Location"] = f"{settings.api_prefix}/media/{media.id}"
    return DataResponse[MediaOut](data=media_to_out(media))


@router.get("/{media_id}", response_model=DataResponse[MediaOut])
def get_media(
    media_id: str,
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    session=Depends(get_db_session),
) -> DataResponse[MediaOut]:
    media = _build_service(session, settings).get_or_404(user.id, media_id)
    return DataResponse[MediaOut](data=media_to_out(media))


@router.get("/{media_id}/content")
def get_media_content(
    media_id: str,
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    session=Depends(get_db_session),
) -> FileResponse:
    service = _build_service(session, settings)
    media = service.get_or_404(user.id, media_id)
    path: Path = service.content_path(media)
    return FileResponse(
        path,
        media_type=media.mime,
        headers=NO_STORE_HEADERS,
    )
