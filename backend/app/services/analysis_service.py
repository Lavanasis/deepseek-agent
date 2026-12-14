"""案例分析编排：流水线 → 证据 → 判定 → 报告，并推送进度事件。"""

import base64
import logging

from app.algo.base import AlgoAdapter
from app.algo.decision.base import DecisionConfig
from app.algo.decision.single import SingleAlgorithmPolicy
from app.algo.errors import AlgoError
from app.analysis.pipelines import get_pipeline
from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.core.storage import LocalStorage
from app.db.session import session_scope
from app.repositories.postgres.cases import PostgresCaseRepository
from app.repositories.postgres.evidence import (
    PostgresCaseReportRepository,
    PostgresEvidenceRepository,
)
from app.repositories.postgres.media import PostgresMediaRepository
from app.schemas.case import (
    done_event,
    error_event,
    progress_event,
)
from app.services.case_event_broker import CaseEventBroker
from app.services.detection_message_service import (
    complete_detection_message,
    fail_detection_message,
)
from app.services.evidence_service import EvidenceService
from app.services.report_service import ReportService, build_chat_summary

logger = logging.getLogger("app.analysis")


class AnalysisService:
    """P1 单算法分析；每一步都用独立短事务，失败必须收敛到 failed。"""

    def __init__(
        self,
        settings: Settings,
        adapter: AlgoAdapter,
        broker: CaseEventBroker,
        storage: LocalStorage,
    ) -> None:
        self._settings = settings
        self._adapter = adapter
        self._broker = broker
        self._storage = storage
        self._evidence_builder = EvidenceService()
        self._policy = SingleAlgorithmPolicy()
        self._reports = ReportService()

    def run(self, case_id: str) -> None:
        try:
            self._run(case_id)
        except AlgoError as exc:
            self._fail(case_id, exc.code, exc.message)
        except AppError as exc:
            self._fail(case_id, exc.code.value, exc.message)
        except Exception:
            logger.exception("案例分析失败 case_id=%s", case_id)
            self._fail(case_id, "INTERNAL_ERROR", "分析失败，请稍后重试")

    def _run(self, case_id: str) -> None:
        with session_scope() as session:
            case = PostgresCaseRepository(session).get(case_id)
            if case is None or case.status == "ready":
                return
            media = PostgresMediaRepository(session).get(case.media_id)
            if media is None:
                raise AppError(
                    404, ErrorCode.RESOURCE_NOT_FOUND, "媒体不存在"
                )
            PostgresCaseRepository(session).mark_status(
                case_id, status="analyzing"
            )

        self._broker.publish(
            case_id, "message", progress_event("preprocess", percent=10)
        )

        outputs = get_pipeline(media.kind).infer(media, self._storage, self._adapter)

        preprocess = dict(outputs[0].face_crop or {})
        face_crop_png_b64 = outputs[0].face_crop_png_b64
        if face_crop_png_b64:
            try:
                preprocess["face_crop_uri"] = self._storage.save_artifact(
                    f"cases/{case_id}/face_crop.png",
                    base64.b64decode(face_crop_png_b64),
                )
            except Exception:
                logger.exception("人脸裁剪图落盘失败 case_id=%s", case_id)

        heatmap_uri = None
        heatmap_png_b64 = outputs[0].heatmap_png_b64
        if heatmap_png_b64:
            try:
                heatmap_uri = self._storage.save_artifact(
                    f"cases/{case_id}/heatmap.png",
                    base64.b64decode(heatmap_png_b64),
                )
                preprocess["heatmap_uri"] = heatmap_uri
            except Exception:
                logger.exception("热力图落盘失败 case_id=%s", case_id)

        with session_scope() as session:
            PostgresCaseRepository(session).update_preprocess(
                case_id, preprocess=preprocess
            )

        self._broker.publish(
            case_id, "message", progress_event("infer", percent=50)
        )

        drafts = self._evidence_builder.build(
            media, outputs, fake_threshold=self._settings.fake_threshold
        )
        with session_scope() as session:
            repository = PostgresEvidenceRepository(session)
            for draft in drafts:
                repository.create(
                    case_id=case_id,
                    media_id=media.id,
                    source=draft.source,
                    type=draft.type,
                    metric=draft.metric,
                    value_num=draft.value_num,
                    value_text=draft.value_text,
                    value_type=draft.value_type,
                    unit=draft.unit,
                    threshold=draft.threshold,
                    region=draft.region,
                    window_start=None,
                    window_end=None,
                    frame_ts_ms=None,
                    artifact_uri=(
                        heatmap_uri if draft.type == "heatmap_metric" else None
                    ),
                    text=draft.text,
                )

        self._broker.publish(
            case_id, "message", progress_event("evidence", percent=75)
        )

        decision = self._policy.decide(
            outputs,
            DecisionConfig(
                fake_threshold=self._settings.fake_threshold,
                real_threshold=self._settings.real_threshold,
            ),
        )
        report, algorithms, decision_payload = self._reports.build(
            case_id=case_id,
            media=media,
            outputs=outputs,
            decision=decision,
            fake_threshold=self._settings.fake_threshold,
            real_threshold=self._settings.real_threshold,
        )

        with session_scope() as session:
            PostgresCaseReportRepository(session).upsert(
                case_id,
                status="ready",
                algorithms=algorithms,
                decision=decision_payload,
                report=report,
            )
            PostgresCaseRepository(session).mark_status(case_id, status="ready")

        # 先把结果写回对话消息，再发布 done，保证前端读到的是最终内容
        try:
            complete_detection_message(case_id, build_chat_summary(report))
        except Exception:
            logger.exception("检测消息回写失败 case_id=%s", case_id)

        self._broker.publish(
            case_id,
            "done",
            done_event(case_id, status="ready", verdict=decision.verdict),
        )

    def _fail(self, case_id: str, code: str, message: str) -> None:
        try:
            with session_scope() as session:
                PostgresCaseRepository(session).mark_status(
                    case_id,
                    status="failed",
                    error_code=code,
                    error_message=message[:255],
                )
        except Exception:
            logger.exception("案例失败状态收敛失败 case_id=%s", case_id)

        # 先回写失败消息，再发布事件，保证前端刷新时状态一致
        try:
            fail_detection_message(case_id, code, message)
        except Exception:
            logger.exception("检测失败消息回写失败 case_id=%s", case_id)

        try:
            self._broker.publish(case_id, "error", error_event(code, message))
        except Exception:
            logger.exception("案例失败事件发布失败 case_id=%s", case_id)
