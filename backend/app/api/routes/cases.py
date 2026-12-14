"""Case 路由：创建唯一检测任务、读取报告、SSE 订阅分析事件。"""

import asyncio

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.responses import FileResponse, StreamingResponse

from app.core.config import Settings, get_settings
from app.core.errors import AppError, ErrorCode
from app.core.idempotency import IdempotencyRegistry
from app.core.storage import LocalStorage
from app.db.session import get_db_session, session_scope
from app.deps.auth import get_current_user, verify_origin
from app.deps.providers import get_idempotency_registry
from app.jobs.runtime import get_runtime
from app.repositories.postgres.cases import PostgresCaseRepository
from app.repositories.postgres.conversations import PostgresConversationRepository
from app.repositories.postgres.evidence import PostgresCaseReportRepository
from app.repositories.postgres.media import PostgresMediaRepository
from app.repositories.users import User
from app.schemas.case import (
    CaseDetailOut,
    CaseOut,
    CreateCaseRequest,
    ReportOut,
    case_to_out,
    error_event,
)
from app.schemas.common import DataResponse
from app.services.case_event_broker import TERMINAL_EVENTS
from app.services.case_service import CaseService
from app.services.chat_service import SSE_HEADERS

router = APIRouter(tags=["cases"])

HEARTBEAT_SECONDS = 15
NO_STORE_HEADERS = {"Cache-Control": "private, no-store"}


def _build_service(session) -> CaseService:
    return CaseService(
        PostgresConversationRepository(session),
        PostgresMediaRepository(session),
        PostgresCaseRepository(session),
        PostgresCaseReportRepository(session),
    )


def _after_seq(request: Request, after_seq: int | None) -> int:
    if after_seq is not None:
        return max(0, after_seq)
    raw = request.headers.get("last-event-id")
    if not raw:
        return 0
    try:
        return max(0, int(raw))
    except ValueError:
        return 0


@router.post(
    "/conversations/{conversation_id}/cases",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=DataResponse[CaseOut],
    dependencies=[Depends(verify_origin)],
)
def create_case(
    conversation_id: str,
    payload: CreateCaseRequest,
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    registry: IdempotencyRegistry = Depends(get_idempotency_registry),
) -> DataResponse[CaseOut]:
    scope = f"cases:create:{user.id}:{conversation_id}"
    key = (request.headers.get("Idempotency-Key") or "").strip()

    if key:
        existing_id = registry.get(scope, key)
        if existing_id is not None:
            with session_scope() as session:
                case = _build_service(session).get_or_404(user.id, existing_id)
            response.headers["Location"] = f"{settings.api_prefix}/cases/{case.id}"
            return DataResponse[CaseOut](data=case_to_out(case))

    with session_scope() as session:
        case = _build_service(session).create(
            user.id, conversation_id, payload.media_id
        )

    # 事务提交后再入队，避免 worker 读不到刚创建的 case
    runtime = get_runtime()
    try:
        runtime.queue.submit(case.id)
    except AppError as exc:
        # 队列满时把 case 收敛为 failed，避免任务永久停在 analyzing
        with session_scope() as session:
            PostgresCaseRepository(session).mark_status(
                case.id,
                status="failed",
                error_code=exc.code.value,
                error_message=exc.message[:255],
            )
        runtime.broker.publish(
            case.id, "error", error_event(exc.code.value, exc.message)
        )
        raise
    if key:
        registry.remember(scope, key, case.id)

    response.headers["Location"] = f"{settings.api_prefix}/cases/{case.id}"
    return DataResponse[CaseOut](data=case_to_out(case))


@router.get("/cases/{case_id}", response_model=DataResponse[CaseDetailOut])
def get_case(
    case_id: str,
    user: User = Depends(get_current_user),
    session=Depends(get_db_session),
) -> DataResponse[CaseDetailOut]:
    case, report = _build_service(session).get_detail(user.id, case_id)
    report_out = ReportOut.model_validate(report.report) if report else None
    return DataResponse[CaseDetailOut](
        data=CaseDetailOut(case=case_to_out(case), report=report_out)
    )


@router.get("/cases/{case_id}/face-crop")
def get_case_face_crop(
    case_id: str,
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    session=Depends(get_db_session),
) -> FileResponse:
    """返回算法 1 实际裁剪并送入模型的人脸图。"""
    case = _build_service(session).get_or_404(user.id, case_id)
    uri = (case.preprocess or {}).get("face_crop_uri")
    if not uri:
        raise AppError(
            404, ErrorCode.RESOURCE_NOT_FOUND, "本次检测没有生成人脸裁剪图"
        )
    storage = LocalStorage(settings.media_dir, settings.artifact_dir)
    path = storage.artifact_path(str(uri))
    if not path.is_file():
        raise AppError(404, ErrorCode.RESOURCE_NOT_FOUND, "人脸裁剪图不存在")
    return FileResponse(
        path, media_type="image/png", headers=NO_STORE_HEADERS
    )


@router.get("/cases/{case_id}/heatmap")
def get_case_heatmap(
    case_id: str,
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    session=Depends(get_db_session),
) -> FileResponse:
    """返回算法 1 的 Grad-CAM 热力图（已叠加在裁剪人脸上）。"""
    case = _build_service(session).get_or_404(user.id, case_id)
    uri = (case.preprocess or {}).get("heatmap_uri")
    if not uri:
        raise AppError(
            404, ErrorCode.RESOURCE_NOT_FOUND, "本次检测没有生成热力图"
        )
    storage = LocalStorage(settings.media_dir, settings.artifact_dir)
    path = storage.artifact_path(str(uri))
    if not path.is_file():
        raise AppError(404, ErrorCode.RESOURCE_NOT_FOUND, "热力图不存在")
    return FileResponse(
        path, media_type="image/png", headers=NO_STORE_HEADERS
    )


@router.post("/cases/{case_id}/events")
async def stream_case_events(
    case_id: str,
    request: Request,
    after_seq: int | None = Query(default=None, ge=0),
    user: User = Depends(get_current_user),
) -> StreamingResponse:
    # 流建立前先校验归属，越权返回 404 JSON，不进入 SSE
    with session_scope() as session:
        _build_service(session).get_or_404(user.id, case_id)

    broker = get_runtime().broker
    start_seq = _after_seq(request, after_seq)

    async def event_stream():
        queue = broker.subscribe(case_id)
        last_seq = start_seq
        try:
            frames = await asyncio.to_thread(broker.replay, case_id, last_seq)
            for frame in frames:
                if frame.seq <= last_seq:
                    continue
                last_seq = frame.seq
                yield frame.to_sse()
            if frames and frames[-1].event in TERMINAL_EVENTS:
                return
            if not frames:
                latest = await asyncio.to_thread(broker.latest, case_id)
                if latest is not None and latest.event in TERMINAL_EVENTS:
                    yield latest.to_sse()
                    return

            while True:
                if await request.is_disconnected():
                    return
                try:
                    frame = await asyncio.wait_for(
                        queue.get(), timeout=HEARTBEAT_SECONDS
                    )
                except TimeoutError:
                    yield ": heartbeat\n\n"
                    continue
                if frame.seq <= last_seq:
                    continue
                last_seq = frame.seq
                yield frame.to_sse()
                if frame.event in TERMINAL_EVENTS:
                    return
        finally:
            broker.unsubscribe(case_id, queue)

    return StreamingResponse(
        event_stream(), media_type="text/event-stream", headers=SSE_HEADERS
    )
