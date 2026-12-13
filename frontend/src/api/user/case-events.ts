import {
  API_BASE,
  ApiError,
  notifySessionExpired,
  toApiError,
} from "@/api/client";
import { createSseParser } from "@/features/user/chat/sse-parser";
import type {
  CaseDoneEvent,
  CaseErrorPayload,
  CaseEventHandlers,
  CaseMessagePayload,
} from "@/types/user/case";

/** 订阅 case 事件：POST + SSE，支持 afterSeq 断线续传。 */
export async function streamCaseEvents(
  caseId: string,
  options: CaseEventHandlers
): Promise<void> {
  const headers: Record<string, string> = {
    Accept: "text/event-stream",
  };
  if (options.afterSeq && options.afterSeq > 0) {
    headers["Last-Event-ID"] = String(options.afterSeq);
  }

  const response = await fetch(`${API_BASE}/cases/${caseId}/events`, {
    method: "POST",
    credentials: "include",
    signal: options.signal,
    headers,
  });

  const contentType = response.headers.get("Content-Type") ?? "";
  if (!response.ok || contentType.includes("application/json")) {
    if (response.status === 401) notifySessionExpired();
    throw await toApiError(response);
  }
  if (!response.body) {
    throw new ApiError(500, {
      error: { code: "INTERNAL_ERROR", message: "事件流不可用" },
    });
  }

  const reader = response.body.getReader();
  const parser = createSseParser({
    onEvent: (event) => {
      if (!event.data) return;
      try {
        const payload = JSON.parse(event.data);
        if (event.event === "message") {
          options.onMessage(payload as CaseMessagePayload);
        } else if (event.event === "done") {
          options.onDone(payload as CaseDoneEvent);
        } else if (event.event === "error") {
          options.onError(payload as CaseErrorPayload);
        }
      } catch {
        // 非法 JSON 事件跳过，不中断整个流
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
