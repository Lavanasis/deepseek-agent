"use client";

import { useEffect } from "react";

import { ApiError } from "@/api/client";
import { streamCaseEvents } from "@/api/user/case-events";
import { useCaseStore } from "@/stores/case-store";
import type { CaseErrorPayload } from "@/types/user/case";

interface Options {
  /** 收到 done / error 后刷新报告。 */
  onTerminal: () => void;
  /** 已有进度序号，断线重连时从该位置续传。 */
  afterSeq?: number;
  /** 仅未完成的检测任务才订阅事件流；已完成/失败的报告不必再建 SSE。 */
  enabled?: boolean;
}

export function useCaseEvents(caseId: string, options: Options): void {
  const { onTerminal, afterSeq = 0, enabled = true } = options;

  useEffect(() => {
    if (!enabled) return;

    const controller = new AbortController();
    const store = useCaseStore.getState();
    // 流已自然结束（收到终态）时不再 abort，避免正常完成的请求被标记为「已取消」
    let finished = false;

    void streamCaseEvents(caseId, {
      signal: controller.signal,
      afterSeq,
      onMessage: (payload) => {
        if (payload.type === "progress") {
          store.appendProgress(caseId, payload);
        }
      },
      onDone: () => {
        onTerminal();
      },
      onError: (payload: CaseErrorPayload) => {
        store.setError(caseId, payload.error);
        onTerminal();
      },
    })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        const message =
          error instanceof ApiError
            ? { code: error.code, message: error.message }
            : { code: "NETWORK_ERROR", message: "事件流连接异常" };
        useCaseStore.getState().setError(caseId, message);
      })
      .finally(() => {
        finished = true;
      });

    return () => {
      if (!finished) controller.abort();
    };
  }, [afterSeq, caseId, enabled, onTerminal]);
}
