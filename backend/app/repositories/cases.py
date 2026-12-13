"""Case 数据模型与仓储契约：一个 conversation 最多一个 case。"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


class CaseAlreadyExists(Exception):
    """conversation 已存在 case，由唯一约束或应用逻辑触发。"""



@dataclass
class Case:
    id: str
    conversation_id: str
    user_id: str
    media_id: str
    status: str
    focus_window: list | None
    mentioned_evidence: list
    preprocess: dict
    error_code: str | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime
    ready_at: datetime | None


class CaseRepository(Protocol):
    """Case 数据访问契约：读取必须带 user_id，创建依赖 conversation 唯一约束。"""

    def get_for_user(self, case_id: str, user_id: str) -> Case | None: ...

    def get(self, case_id: str) -> Case | None: ...

    def get_by_conversation(
        self, conversation_id: str, user_id: str
    ) -> Case | None: ...

    def create(
        self,
        *,
        conversation_id: str,
        user_id: str,
        media_id: str,
        case_id: str | None = None,
    ) -> Case: ...

    def mark_status(
        self,
        case_id: str,
        *,
        status: str,
        error_code: str | None = None,
        error_message: str | None = None,
        at: datetime | None = None,
    ) -> Case | None: ...

    def update_preprocess(
        self, case_id: str, *, preprocess: dict, at: datetime | None = None
    ) -> None: ...

    def update_focus(
        self,
        case_id: str,
        *,
        focus_window: list | None,
        mentioned_evidence: list,
        at: datetime | None = None,
    ) -> None: ...
