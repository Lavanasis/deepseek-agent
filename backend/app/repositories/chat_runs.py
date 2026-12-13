"""一次生成尝试的记录契约：关联用户消息与助手回复，并保存可观测指标。"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass
class ChatRun:
    id: str
    conversation_id: str
    user_id: str
    user_message_id: str
    assistant_message_id: str
    model: str
    status: str
    first_token_ms: int | None
    duration_ms: int | None
    prompt_tokens: int | None
    completion_tokens: int | None
    error_code: str | None
    created_at: datetime
    finished_at: datetime | None


class ChatRunRepository(Protocol):
    """生成尝试记录：用于关联用户消息与助手回复，并记录可观测指标。"""

    def create(
        self,
        *,
        conversation_id: str,
        user_id: str,
        user_message_id: str,
        assistant_message_id: str,
        model: str,
        run_id: str | None = None,
    ) -> ChatRun: ...

    def get_latest_for_user_message(
        self, user_message_id: str, user_id: str
    ) -> ChatRun | None: ...

    def get_by_assistant_message(
        self, assistant_message_id: str, user_id: str
    ) -> ChatRun | None: ...

    def mark_running(self, run_id: str) -> None: ...

    def finish(
        self,
        run_id: str,
        *,
        status: str,
        finished_at: datetime,
        first_token_ms: int | None = None,
        duration_ms: int | None = None,
        prompt_tokens: int | None = None,
        completion_tokens: int | None = None,
        error_code: str | None = None,
    ) -> None: ...

    def converge_stale(self, *, older_than: datetime) -> int: ...

    def delete_older_than(self, cutoff: datetime) -> int: ...
