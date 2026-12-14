"""case 追问分支：只替换上下文，不改动普通对话行为。"""

import re
from dataclasses import replace

from app.agent.case_context_builder import build_case_system_prompt
from app.agent.intent_router import Intent, route
from app.core.errors import AppError, ErrorCode
from app.repositories.cases import CaseRepository
from app.repositories.evidence import CaseReportRepository, EvidenceRepository
from app.services.message_service import PreparedReply

# 只有用户明确要数字时，才把原始技术指标注入上下文
TECHNICAL_QUESTION_PATTERN = re.compile(
    r"具体|数值|数字|多少|均值|平均值|最大值|占比|比例|"
    r"logits|分支|head|量化表|模型内部|几个判断|内部指标"
)


def _wants_technical_detail(text: str) -> bool:
    return bool(TECHNICAL_QUESTION_PATTERN.search(text))


class CaseChatService:
    """把当前 case 的证据注入追问上下文。

    无 case 时原样返回；daily_chat 也原样返回，避免纯知识问题污染 case 证据。
    """

    def __init__(
        self,
        cases: CaseRepository,
        reports: CaseReportRepository,
        evidences: EvidenceRepository,
    ) -> None:
        self._cases = cases
        self._reports = reports
        self._evidences = evidences

    def apply(self, prepared: PreparedReply, *, text: str) -> PreparedReply:
        case = self._cases.get_by_conversation(
            prepared.conversation_id, prepared.user_id
        )
        decision = route(
            text=text,
            has_media=False,
            case_exists=case is not None,
        )

        if decision.intent is Intent.NEW_DETECTION:
            raise AppError(
                422,
                ErrorCode.VALIDATION_FAILED,
                "请通过「新建检测」上传图片或视频直链",
            )

        if case is None or decision.intent is Intent.DAILY_CHAT:
            return prepared

        report = self._reports.get(case.id)
        evidences = self._evidences.list_for_case(case.id)
        system_prompt = build_case_system_prompt(
            case=case,
            report=report,
            evidences=evidences,
            include_technical=_wants_technical_detail(text),
        )
        return replace(
            prepared,
            context=[
                {"role": "system", "content": system_prompt},
                *prepared.history,
            ],
        )
