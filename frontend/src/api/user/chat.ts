import {
  API_BASE,
  ApiError,
  apiFetchPaged,
  dedupeInFlight,
  newRequestId,
  notifySessionExpired,
  toApiError,
} from "@/api/client";
import { createSseParser } from "@/features/user/chat/sse-parser";
import type { PagedEnvelope } from "@/types/common";
import type {
  ChatDelta,
  ChatDone,
  ChatErrorPayload,
  ChatStart,
  Message,
  SendMessagePayload,
  StreamOptions,
} from "@/types/user/chat";

function query(params: { cursor?: string; limit?: number }): string {
  const search = new URLSearchParams();
  if (params.cursor) search.set("cursor", params.cursor);
  if (params.limit) search.set("limit", String(params.limit));
  const value = search.toString();
  return value ? `?${value}` : "";
}

export function listMessages(
  conversationId: string,
  params: { cursor?: string; limit?: number } = {}
): Promise<PagedEnvelope<Message>> {
  const key = `messages:${conversationId}:${params.cursor ?? ""}:${params.limit ?? ""}`;
  return dedupeInFlight(key, () =>
    apiFetchPaged<Message>(
      `/conversations/${conversationId}/messages${query(params)}`
    )
  );
}

/**
 * 解析 SSE 流：
 * - 首条 `message` 事件携带 conversationId / userMessageId / messageId（开始事件）；
 * - 后续 `message` 事件只携带 text（增量内容）；
 * - `done` 携带终态，`error` 携带 `{ error: { code, message, details } }`。
 */
async function consumeStream(
  response: Response,
  options: StreamOptions
): Promise<void> {
  const contentType = response.headers.get("Content-Type") ?? "";

  if (!response.ok || contentType.includes("application/json")) {
    if (response.status === 401) notifySessionExpired();
    throw await toApiError(response);
  }
  if (!response.body) {
    throw new ApiError(500, {
      error: { code: "INTERNAL_ERROR", message: "流式响应不可用" },
    });
  }

  const reader = response.body.getReader();
  const parser = createSseParser({
    onEvent: (event) => {
      if (!event.data) return;
      try {
        const payload = JSON.parse(event.data);
        if (event.event === "message") {
          if (payload.conversationId) {
            options.onStart(payload as ChatStart);
            return;
          }
          const text = (payload as ChatDelta).text;
          if (text) options.onDelta(text);
        } else if (event.event === "done") {
          options.onDone(payload as ChatDone);
        } else if (event.event === "error") {
          options.onError(payload as ChatErrorPayload);
        }
      } catch {
        // 非法 JSON 事件直接跳过，不中断整个流
      }
    },
  });

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      if (value) parser.feed(value);
    }
    parser.end();
  } finally {
    reader.releaseLock();
  }
}

export async function streamMessage(
  conversationId: string,
  payload: SendMessagePayload,
  options: StreamOptions
): Promise<void> {
  const response = await fetch(
    `${API_BASE}/conversations/${conversationId}/messages`,
    {
      method: "POST",
      credentials: "include",
      signal: options.signal,
      headers: {
        "Content-Type": "application/json",
        Accept: "text/event-stream",
        // 同一次发送意图复用同一个幂等键，网络重发时服务端返回首次结果
        "Idempotency-Key": payload.clientMessageId,
      },
      body: JSON.stringify(payload),
    }
  );
  await consumeStream(response, options);
}

export async function retryMessage(
  messageId: string,
  options: StreamOptions
): Promise<void> {
  const response = await fetch(`${API_BASE}/messages/${messageId}/retry`, {
    method: "POST",
    credentials: "include",
    signal: options.signal,
    headers: {
      Accept: "text/event-stream",
      "Idempotency-Key": newRequestId(),
    },
  });
  await consumeStream(response, options);
}

/** 停止生成：`POST /messages/{id}/stop`，已是终态时服务端幂等返回成功。 */
export async function stopMessage(messageId: string): Promise<void> {
  try {
    await fetch(`${API_BASE}/messages/${messageId}/stop`, {
      method: "POST",
      credentials: "include",
      signal: AbortSignal.timeout(2000),
    });
  } catch {
    // 停止请求失败不影响前端本地中断
  }
}
