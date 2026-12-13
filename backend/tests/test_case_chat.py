"""case 追问上下文：只替换系统提示词，不改变普通对话行为。"""

from datetime import datetime, timezone

import pytest

from app.core.errors import AppError
from app.repositories.cases import Case
from app.repositories.evidence import CaseReport, Evidence
from app.repositories.messages import Message
from app.services.case_chat_service import CaseChatService
from app.services.message_service import PreparedReply

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def make_message(role: str, content: str, message_id: str) -> Message:
    return Message(
        id=message_id,
        conversation_id="conv_1",
        user_id="u_1",
        role=role,
        content=content,
        status="completed",
        client_message_id=None,
        model=None,
        prompt_tokens=None,
        completion_tokens=None,
        finish_reason=None,
        error_code=None,
        error_message=None,
        cancel_requested_at=None,
        created_at=NOW,
        updated_at=NOW,
        completed_at=NOW,
    )


def make_prepared(history: list[dict[str, str]] | None = None) -> PreparedReply:
    selected = history or []
    return PreparedReply(
        conversation_id="conv_1",
        user_id="u_1",
        user_message=make_message("user", "为什么概率这么高", "msg_u"),
        assistant_message=make_message("assistant", "", "msg_a"),
        run_id="run_1",
        model="deepseek-chat",
        context=[{"role": "system", "content": "plain"}, *selected],
        history=selected,
    )


def make_case() -> Case:
    return Case(
        id="c_1",
        conversation_id="conv_1",
        user_id="u_1",
        media_id="m_1",
        status="ready",
        focus_window=None,
        mentioned_evidence=[],
        preprocess={},
        error_code=None,
        error_message=None,
        created_at=NOW,
        updated_at=NOW,
        ready_at=NOW,
    )


def make_report() -> CaseReport:
    return CaseReport(
        case_id="c_1",
        status="ready",
        algorithms=[],
        decision={
            "verdict": "fake",
            "prob": 0.93,
            "threshold": 0.8,
            "mode": "single",
            "algorithmIds": ["algo_a"],
        },
        report={"confidenceNote": "单一模型判断"},
        generated_at=NOW,
    )


def make_evidence() -> Evidence:
    return Evidence(
        id="ev_001",
        case_id="c_1",
        media_id="m_1",
        source="algo_a@v1.0.0",
        type="global_prob",
        metric="fake_probability",
        value_num=0.93,
        value_text=None,
        value_type="number",
        unit="probability",
        threshold=0.8,
        region="whole_face",
        window_start=None,
        window_end=None,
        frame_ts_ms=None,
        artifact_uri=None,
        text="算法 1 输出的伪造概率为 0.93",
        created_at=NOW,
    )


class FakeCases:
    def __init__(self, case: Case | None) -> None:
        self.case = case

    def get_by_conversation(self, conversation_id: str, user_id: str) -> Case | None:
        if self.case is None:
            return None
        if self.case.conversation_id != conversation_id or self.case.user_id != user_id:
            return None
        return self.case


class FakeReports:
    def __init__(self, report: CaseReport | None) -> None:
        self.report = report

    def get(self, case_id: str) -> CaseReport | None:
        return self.report


class FakeEvidences:
    def __init__(self, items: list[Evidence]) -> None:
        self.items = items

    def list_for_case(self, case_id: str) -> list[Evidence]:
        return self.items


def make_service(
    case: Case | None,
    report: CaseReport | None = make_report(),
    evidences: list[Evidence] | None = None,
) -> CaseChatService:
    return CaseChatService(
        FakeCases(case),
        FakeReports(report),
        FakeEvidences(evidences or [make_evidence()]),
    )


def test_followup_injects_evidence_and_keeps_history() -> None:
    history = [{"role": "user", "content": "上一轮问题"}]
    prepared = make_prepared(history)

    result = make_service(make_case()).apply(prepared, text="为什么概率这么高")

    system = result.context[0]["content"]
    assert "【证据集】" in system
    assert "ev_001" in system
    assert "fake_probability=0.9300" in system
    assert "单一模型判断" in system
    assert result.context[1:] == history


def test_knowledge_question_keeps_plain_context() -> None:
    prepared = make_prepared()

    result = make_service(make_case()).apply(prepared, text="什么是换脸？")

    assert result is prepared
    assert result.context[0]["content"] == "plain"


def test_no_case_keeps_plain_context() -> None:
    prepared = make_prepared()

    result = make_service(None).apply(prepared, text="今天天气怎么样？")

    assert result is prepared


def test_detection_request_without_case_is_rejected() -> None:
    prepared = make_prepared()

    with pytest.raises(AppError) as exc:
        make_service(None).apply(prepared, text="帮我检测这张图")

    assert exc.value.status_code == 422
    assert exc.value.code.value == "VALIDATION_FAILED"


def test_knowledge_question_without_case_is_not_rejected() -> None:
    prepared = make_prepared()

    result = make_service(None).apply(
        prepared, text="怎么判断一张照片是否被换脸？"
    )

    assert result is prepared
