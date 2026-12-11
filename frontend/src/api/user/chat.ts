import {
  API_BASE,
  ApiError,
  apiFetch,
  notifySessionExpired,
  toApiError,
} from "@/api/client";
import { createSseParser } from "@/features/user/chat/sse-parser";
import type {
  ChatDone,
  ChatMeta,
  ChatStreamError,
  MessageListResponse,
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
): Promise<MessageListResponse> {
  return apiFetch<MessageListResponse>(
    `/conversations/${conversationId}/messages${query(params)}`
  );
}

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
    throw new ApiError(500, { message: "流式响应不可用" });
  }

  const reader = response.body.getReader();
  const parser = createSseParser({
    onEvent: (event) => {
      if (!event.data) return;
      try {
        const payload = JSON.parse(event.data);
        if (event.event === "meta") options.onMeta(payload as ChatMeta);
        else if (event.event === "delta") {
          const text = (payload as { text?: string }).text;
          if (text) options.onDelta(text);
        } else if (event.event === "done") options.onDone(payload as ChatDone);
        else if (event.event === "error") {
          options.onError(payload as ChatStreamError);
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
    headers: { Accept: "text/event-stream" },
  });
  await consumeStream(response, options);
}

export async function cancelMessage(messageId: string): Promise<void> {
  try {
    await fetch(`${API_BASE}/messages/${messageId}/cancel`, {
      method: "POST",
      credentials: "include",
      signal: AbortSignal.timeout(2000),
    });
  } catch {
    // 取消请求失败不影响前端本地中断
  }
}
