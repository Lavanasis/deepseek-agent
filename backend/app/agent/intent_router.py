"""三类意图规则路由：规则优先，本期不调用 LLM。

路由顺序对应方案 §8.1：
R0 带媒体 → new_detection
R1 有 case 且指向 case → followup_detection
R2 有 case 且是检测请求 → followup_detection
R3 无 case 且是明确检测请求 → new_detection（缺媒体，由调用方提示上传）
R4 其他 → daily_chat

R2/R3 会排除“什么是/怎么判断/原理”这类知识问题，避免把普通问答误判成检测。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum


class Intent(StrEnum):
    DAILY_CHAT = "daily_chat"
    NEW_DETECTION = "new_detection"
    FOLLOWUP_DETECTION = "followup_detection"


@dataclass(frozen=True)
class IntentDecision:
    intent: Intent
    focus_window: tuple[float, float] | None = None
    reason: str = ""


_DETECTION_WORDS = (
    "检测",
    "鉴定",
    "鉴伪",
    "真假",
    "是不是AI",
    "伪造",
    "换脸",
    "帮我看看",
    "看一下",
)

_REFER_WORDS = (
    "证据",
    "热力图",
    "置信度",
    "概率",
    "判定",
    "结论",
    "这个",
    "这张图",
    "这张照片",
    "这个视频",
    "刚才",
    "上面",
    "它",
    "为什么",
    "凭什么",
    "哪一段",
    "哪一帧",
)

_KNOWLEDGE_WORDS = (
    "什么是",
    "怎么",
    "如何",
    "为什么",
    "原理",
    "区别",
    "介绍",
    "讲讲",
    "科普",
    "是什么",
    "有哪些",
    "通常",
    "一般",
    "常见",
    "破绽",
)

# 只有明确指向某个媒体，才把“检测”当成检测请求；否则视为知识问答。
_MEDIA_REFERENCES = (
    "这张图",
    "这张照片",
    "这个视频",
    "这段视频",
    "该图",
    "该视频",
    "这张",
    "这个文件",
    "上传",
)

_IMPERATIVE_WORDS = (
    "帮我检测",
    "帮我鉴定",
    "检测一下",
    "鉴定一下",
    "看看这张",
    "检测这张",
    "鉴定这张",
    "检测这个",
    "鉴定这个",
)

_RANGE_PATTERN = re.compile(
    r"(\d+(?:\.\d+)?)\s*(?:-|~|到|至)\s*(\d+(?:\.\d+)?)\s*秒"
)
_POINT_PATTERN = re.compile(r"(?:第\s*)?(\d+(?:\.\d+)?)\s*秒")
_MINUTE_PATTERN = re.compile(r"(\d+)\s*分\s*(\d+)\s*秒")
_CLOCK_PATTERN = re.compile(r"(\d{1,2}):(\d{2})")


def route(*, text: str, has_media: bool, case_exists: bool) -> IntentDecision:
    """按固定优先级给出意图，不做语义猜测。"""
    normalized = " ".join(text.split())

    if has_media:
        return IntentDecision(Intent.NEW_DETECTION, reason="R0 请求携带媒体")

    window = _extract_window(normalized)
    if case_exists and _refers_to_case(normalized, window):
        return IntentDecision(
            Intent.FOLLOWUP_DETECTION,
            focus_window=window,
            reason="R1 指向当前 case",
        )

    if (
        case_exists
        and _asks_detection(normalized)
        and not _is_knowledge_question(normalized)
    ):
        return IntentDecision(
            Intent.FOLLOWUP_DETECTION,
            focus_window=window,
            reason="R2 对当前 case 再次提问",
        )

    if not case_exists and _looks_like_detection_request(normalized):
        return IntentDecision(
            Intent.NEW_DETECTION,
            focus_window=window,
            reason="R3 检测请求缺少媒体",
        )

    return IntentDecision(Intent.DAILY_CHAT, reason="R4 普通对话")


def _asks_detection(text: str) -> bool:
    return any(word in text for word in _DETECTION_WORDS)


def _is_knowledge_question(text: str) -> bool:
    return any(word in text for word in _KNOWLEDGE_WORDS)


def _looks_like_detection_request(text: str) -> bool:
    """只有明确指向媒体的检测请求才算 new_detection，知识问题仍走 daily_chat。"""
    if not _asks_detection(text) or _is_knowledge_question(text):
        return False
    return any(
        word in text for word in (*_MEDIA_REFERENCES, *_IMPERATIVE_WORDS)
    )


def _refers_to_case(text: str, window: tuple[float, float] | None) -> bool:
    if window is not None:
        return True
    return any(word in text for word in _REFER_WORDS)


def _extract_window(text: str) -> tuple[float, float] | None:
    """从文本中提取用户明确提到的时间段；提取不到返回 None。"""
    match = _RANGE_PATTERN.search(text)
    if match is not None:
        start, end = sorted((float(match.group(1)), float(match.group(2))))
        if 0 <= start < end:
            return start, end

    match = _MINUTE_PATTERN.search(text)
    if match is not None:
        point = float(int(match.group(1)) * 60 + int(match.group(2)))
        return point, point + 5.0

    match = _CLOCK_PATTERN.search(text)
    if match is not None:
        point = float(int(match.group(1)) * 60 + int(match.group(2)))
        return point, point + 5.0

    match = _POINT_PATTERN.search(text)
    if match is not None:
        point = float(match.group(1))
        return point, point + 5.0

    return None
