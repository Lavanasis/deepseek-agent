"""Case 业务：会话归属校验、一对一约束、状态机与详情读取。"""

from app.core.errors import AppError, ErrorCode
from app.repositories.cases import Case, CaseAlreadyExists, CaseRepository
from app.repositories.conversations import ConversationRepository
from app.repositories.evidence import (
    CaseReport,
    CaseReportRepository,
    Evidence,
    EvidenceRepository,
)
from app.repositories.media import MediaRepository


class CaseService:
    def __init__(
        self,
        conversations: ConversationRepository,
        media: MediaRepository,
        cases: CaseRepository,
        evidences: EvidenceRepository,
        reports: CaseReportRepository,
    ) -> None:
        self._conversations = conversations
        self._media = media
        self._cases = cases
        self._evidences = evidences
        self._reports = reports

    def create(self, user_id: str, conversation_id: str, media_id: str) -> Case:
        conversation = self._conversations.get_for_user(conversation_id, user_id)
        if conversation is None:
            raise AppError(404, ErrorCode.RESOURCE_NOT_FOUND, "会话不存在")

        media = self._media.get_for_user(media_id, user_id)
        if media is None:
            raise AppError(404, ErrorCode.RESOURCE_NOT_FOUND, "媒体不存在")
        if media.status != "ready":
            raise AppError(409, ErrorCode.CONFLICT, "媒体尚未就绪，请稍后再试")

        if self._cases.get_by_conversation(conversation_id, user_id) is not None:
            raise AppError(
                409,
                ErrorCode.CASE_ALREADY_EXISTS,
                "该会话已有检测任务，请新建会话后再上传媒体",
            )
        try:
            return self._cases.create(
                conversation_id=conversation_id,
                user_id=user_id,
                media_id=media_id,
            )
        except CaseAlreadyExists as exc:
            raise AppError(
                409,
                ErrorCode.CASE_ALREADY_EXISTS,
                "该会话已有检测任务，请新建会话后再上传媒体",
            ) from exc

    def get_or_404(self, user_id: str, case_id: str) -> Case:
        case = self._cases.get_for_user(case_id, user_id)
        if case is None:
            raise AppError(404, ErrorCode.RESOURCE_NOT_FOUND, "检测任务不存在")
        return case

    def get_detail(
        self, user_id: str, case_id: str
    ) -> tuple[Case, CaseReport | None, list[Evidence]]:
        case = self.get_or_404(user_id, case_id)
        report = self._reports.get(case.id)
        evidences = self._evidences.list_for_case(case.id)
        return case, report, evidences
