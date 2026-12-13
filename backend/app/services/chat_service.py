"""流式对话编排：转发增量、节流落库，并处理取消、心跳与生成终态。"""

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator
from datetime import datetime, timezone

from anyio import to_thread

from app.core.config import Settings
from app.db.session import session_scope
from app.repositories.postgres.chat_runs import PostgresChatRunRepository
from app.repositories.postgres.messages import PostgresMessageRepository
from app.schemas.chat import (
    ChatDeltaOut,
    ChatStartOut,
    chat_error_event,
)
from app.services.cancel_registry import CancelRegistry, ConcurrencyGuard
from app.services.deepseek_client import (
    DeepSeekClient,
    LlmDelta,
    LlmError,
    LlmFinished,
    LlmUsage,
)
from app.services.message_service import PreparedReply

logger = logging.getLogger("app.chat")

HEARTBEAT_INTERVAL_SECONDS = 15
PERSIST_INTERVAL_SECONDS = 0.4
PERSIST_CHARS = 200

SSE_HEADERS = {
    "Cache-Control": "no-cache, no-transform",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


def sse(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _now() -> datetime:
    return datetime.now(timezone.utc)


class ChatService:
    """流式对话编排：逐 chunk 转发、节流落库、终态收敛。

    取消标记仅在当前进程内可靠，多实例部署需替换为 Redis/DB 轮询。
    """

    def __init__(
        self,
        settings: Settings,
        client: DeepSeekClient,
        cancel_registry: CancelRegistry,
        concurrency: ConcurrencyGuard,
    ) -> None:
        self._settings = settings
        self._client = client
        self._cancel_registry = cancel_registry
        self._concurrency = concurrency

    def acquire_slot(self, user_id: str) -> str | None:
        return self._concurrency.acquire(
            user_id, self._settings.chat_max_concurrent_streams
        )

    def release_slot(self, user_id: str, token: str) -> None:
        self._concurrency.release(user_id, token)

    async def stream(
        self, prepared: PreparedReply, slot_token: str
    ) -> AsyncIterator[str]:
        assistant_id = prepared.assistant_message.id
        cancel_event = self._cancel_registry.register(assistant_id)

        started = time.monotonic()
        first_token_ms: int | None = None
        buffer: list[str] = []
        char_count = 0
        persisted_chars = 0
        last_persist_at = started
        usage: LlmUsage | None = None
        finish_reason = "stop"
        timeout_error: LlmError | None = None
        iterator = None
        task: asyncio.Task | None = None

        try:
            # 首条 message 事件携带消息 ID 与会话 ID，保证前端先拿到服务端 ID
            yield sse(
                "message",
                ChatStartOut(
                    conversation_id=prepared.conversation_id,
                    user_message_id=prepared.user_message.id,
                    message_id=assistant_id,
                    model=prepared.model,
                    context_truncated=prepared.context_truncated,
                ).model_dump(by_alias=True),
            )

            if prepared.replay:
                stored = prepared.assistant_message
                if stored.content:
                    yield sse(
                        "message",
                        ChatDeltaOut(
                            message_id=assistant_id, text=stored.content
                        ).model_dump(by_alias=True),
                    )
                if stored.status == "completed":
                    yield sse(
                        "done",
                        {
                            "messageId": assistant_id,
                            "finishReason": stored.finish_reason or "stop",
                        },
                    )
                else:
                    yield sse(
                        "error",
                        chat_error_event(
                            stored.error_code or "INTERNAL_ERROR",
                            stored.error_message or "生成失败，请重试",
                            retryable=True,
                            finish_reason=stored.finish_reason or "upstream_error",
                        ),
                    )
                return

            iterator = self._client.stream(prepared.context)
            task = asyncio.create_task(iterator.__anext__())

            while True:
                if cancel_event.is_set():
                    finish_reason = "user_canceled"
                    break

                elapsed = time.monotonic() - started
                if elapsed >= self._settings.chat_max_duration_seconds:
                    timeout_error = LlmError(
                        "LLM_TIMEOUT",
                        "生成超时，请重试",
                        http_status=504,
                        finish_reason="timeout",
                        retryable=True,
                    )
                    break

                # 等待上限同时受心跳间隔与剩余总时长约束，避免超时后继续读上游
                wait_timeout = min(
                    HEARTBEAT_INTERVAL_SECONDS,
                    max(0.1, self._settings.chat_max_duration_seconds - elapsed),
                )
                done, _ = await asyncio.wait({task}, timeout=wait_timeout)
                if not done:
                    # 上游暂无输出：发送心跳注释，保持连接存活
                    yield ": heartbeat\n\n"
                    continue

                try:
                    event = task.result()
                except StopAsyncIteration:
                    break
                task = asyncio.create_task(iterator.__anext__())

                if isinstance(event, LlmDelta):
                    if first_token_ms is None:
                        first_token_ms = int((time.monotonic() - started) * 1000)
                        await to_thread.run_sync(self._mark_generating, prepared)
                    buffer.append(event.text)
                    char_count += len(event.text)
                    yield sse(
                        "message",
                        ChatDeltaOut(
                            message_id=assistant_id, text=event.text
                        ).model_dump(by_alias=True),
                    )

                    now = time.monotonic()
                    if (
                        now - last_persist_at >= PERSIST_INTERVAL_SECONDS
                        or char_count - persisted_chars >= PERSIST_CHARS
                    ):
                        await to_thread.run_sync(
                            self._persist_progress, assistant_id, "".join(buffer)
                        )
                        last_persist_at = now
                        persisted_chars = char_count
                elif isinstance(event, LlmUsage):
                    usage = event
                elif isinstance(event, LlmFinished):
                    finish_reason = event.finish_reason

            if cancel_event.is_set():
                finish_reason = "user_canceled"

            # 超过最大生成时长：定稿 failed / timeout，并通知前端
            if timeout_error is not None and not cancel_event.is_set():
                await to_thread.run_sync(
                    self._finalize,
                    prepared,
                    "failed",
                    "".join(buffer),
                    "timeout",
                    usage,
                    timeout_error,
                    first_token_ms,
                    int((time.monotonic() - started) * 1000),
                )
                try:
                    yield sse(
                        "error",
                        chat_error_event(
                            timeout_error.code,
                            timeout_error.message,
                            retryable=timeout_error.retryable,
                            finish_reason=timeout_error.finish_reason,
                        ),
                    )
                except (asyncio.CancelledError, GeneratorExit):
                    raise
                return

            await to_thread.run_sync(
                self._finalize,
                prepared,
                "canceled" if cancel_event.is_set() else "completed",
                "".join(buffer),
                finish_reason,
                usage,
                None,
                first_token_ms,
                int((time.monotonic() - started) * 1000),
            )

            if not cancel_event.is_set():
                payload: dict[str, object] = {
                    "messageId": assistant_id,
                    "finishReason": finish_reason,
                }
                if usage is not None:
                    payload["usage"] = {
                        "promptTokens": usage.prompt_tokens,
                        "completionTokens": usage.completion_tokens,
                    }
                yield sse("done", payload)

        except LlmError as exc:
            await to_thread.run_sync(
                self._finalize,
                prepared,
                "failed",
                "".join(buffer),
                exc.finish_reason,
                usage,
                exc,
                first_token_ms,
                int((time.monotonic() - started) * 1000),
            )
            try:
                yield sse(
                    "error",
                    chat_error_event(
                        exc.code,
                        exc.message,
                        retryable=exc.retryable,
                        finish_reason=exc.finish_reason,
                    ),
                )
            except (asyncio.CancelledError, GeneratorExit):
                raise
        except (asyncio.CancelledError, GeneratorExit):
            # 客户端断开或任务被取消：有 cancel 标记落 canceled，否则 interrupted
            self._finalize_sync(
                prepared,
                "canceled" if cancel_event.is_set() else "interrupted",
                "".join(buffer),
                "user_canceled" if cancel_event.is_set() else "abnormal_interrupt",
                usage,
                None,
                first_token_ms,
                int((time.monotonic() - started) * 1000),
            )
            raise
        except Exception:
            logger.exception("流式生成出现未处理异常")
            error = LlmError(
                "INTERNAL_ERROR",
                "服务内部错误，请重试",
                http_status=500,
                finish_reason="upstream_error",
                retryable=True,
            )
            self._finalize_sync(
                prepared,
                "failed",
                "".join(buffer),
                "upstream_error",
                usage,
                error,
                first_token_ms,
                int((time.monotonic() - started) * 1000),
            )
            try:
                yield sse(
                    "error",
                    chat_error_event(
                        error.code,
                        error.message,
                        retryable=error.retryable,
                        finish_reason=error.finish_reason,
                    ),
                )
            except (asyncio.CancelledError, GeneratorExit):
                raise
        finally:
            try:
                if task is not None and not task.done():
                    task.cancel()
                    try:
                        await asyncio.shield(
                            asyncio.gather(task, return_exceptions=True)
                        )
                    except BaseException:
                        pass
                if iterator is not None:
                    try:
                        await iterator.aclose()
                    except BaseException:
                        pass
            finally:
                self._cancel_registry.unregister(assistant_id)
                self.release_slot(prepared.user_id, slot_token)

    # ---- 短事务落库 -------------------------------------------------

    def _mark_generating(self, prepared: PreparedReply) -> None:
        with session_scope() as session:
            PostgresMessageRepository(session).set_generating(
                prepared.assistant_message.id,
                model=prepared.model,
                at=_now(),
            )
            PostgresChatRunRepository(session).mark_running(prepared.run_id)

    def _persist_progress(self, assistant_id: str, content: str) -> None:
        with session_scope() as session:
            PostgresMessageRepository(session).update_content(
                assistant_id, content=content, at=_now()
            )

    def _finalize_sync(
        self,
        prepared: PreparedReply,
        status: str,
        content: str,
        finish_reason: str,
        usage: LlmUsage | None,
        error: LlmError | None,
        first_token_ms: int | None,
        duration_ms: int,
    ) -> None:
        try:
            self._finalize(
                prepared,
                status,
                content,
                finish_reason,
                usage,
                error,
                first_token_ms,
                duration_ms,
            )
        except Exception:
            logger.exception(
                "终态落库失败 message_id=%s", prepared.assistant_message.id
            )

    def _finalize(
        self,
        prepared: PreparedReply,
        status: str,
        content: str,
        finish_reason: str,
        usage: LlmUsage | None,
        error: LlmError | None,
        first_token_ms: int | None,
        duration_ms: int,
    ) -> None:
        with session_scope() as session:
            messages = PostgresMessageRepository(session)
            runs = PostgresChatRunRepository(session)
            current = messages.get_for_user(
                prepared.assistant_message.id, prepared.user_id
            )
            if current is None:
                return
            if current.status not in ("pending", "generating"):
                return

            effective_status = status
            effective_finish = finish_reason
            # 取消标记优先：即使因断开/上游异常结束，也收敛为 canceled
            if current.cancel_requested_at is not None:
                effective_status = "canceled"
                effective_finish = "user_canceled"

            if usage is not None:
                prompt_tokens = usage.prompt_tokens
                completion_tokens = usage.completion_tokens
            else:
                context_chars = sum(len(item["content"]) for item in prepared.context)
                prompt_tokens = max(1, context_chars // 2)
                completion_tokens = max(0, len(content) // 2)

            finished_at = _now()
            messages.finalize(
                prepared.assistant_message.id,
                status=effective_status,
                content=content,
                finish_reason=effective_finish,
                completed_at=finished_at,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                error_code=error.code if error else None,
                error_message=error.message if error else None,
            )
            runs.finish(
                prepared.run_id,
                status=effective_status,
                finished_at=finished_at,
                first_token_ms=first_token_ms,
                duration_ms=duration_ms,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                error_code=error.code if error else None,
            )
