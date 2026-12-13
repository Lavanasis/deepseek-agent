"""把检测结果回写到对话消息：即使 SSE 断开，聊天记录也能收敛。"""

from app.db.session import session_scope
from app.repositories.postgres.messages import PostgresMessageRepository


def complete_detection_message(case_id: str, content: str) -> int:
    with session_scope() as session:
        return PostgresMessageRepository(session).finalize_for_case(
            case_id,
            status="completed",
            content=content,
            finish_reason="stop",
        )


def fail_detection_message(case_id: str, code: str, message: str) -> int:
    with session_scope() as session:
        return PostgresMessageRepository(session).finalize_for_case(
            case_id,
            status="failed",
            content="",
            finish_reason="upstream_error",
            error_code=code,
            error_message=message,
        )
