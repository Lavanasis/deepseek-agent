import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError } from "@/api/client";
import { cancelMessage, retryMessage, streamMessage } from "@/api/user/chat";
import { createConversation, getConversation } from "@/api/user/conversations";
import { useChatStore, selectIsGenerating } from "@/stores/chat-store";
import type {
  ChatDone,
  ChatMeta,
  ChatStreamError,
  ChatStreamOptions,
  ChatStreamResult,
  FinishReason,
  Message,
  MessageStatus,
  StreamOptions,
} from "@/types/user/chat";

const FLUSH_INTERVAL_MS = 50;
const MAX_BUFFER_CHARS = 8192;

function nowIso(): string {
  return new Date().toISOString();
}

export function useChatStream(
  conversationId: string | null,
  options: ChatStreamOptions = {}
): ChatStreamResult {
  const generating = useChatStore(selectIsGenerating(conversationId));
  const [starting, setStarting] = useState(false);

  const renderBufferRef = useRef("");
  const flushTimerRef = useRef<number | null>(null);
  const assistantIdRef = useRef<string | null>(null);
  const tempAssistantIdRef = useRef<string | null>(null);
  const tempUserIdRef = useRef<string | null>(null);
  const conversationIdRef = useRef<string | null>(conversationId);
  const clientMessageIdRef = useRef<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const stoppedRef = useRef(false);
  const terminalRef = useRef(false);
  const startingRef = useRef(false);
  const mountedRef = useRef(true);

  useEffect(() => {
    conversationIdRef.current = conversationId;
  }, [conversationId]);

  const flush = useCallback(() => {
    const text = renderBufferRef.current;
    if (!text) return;
    renderBufferRef.current = "";
    const cid = conversationIdRef.current;
    const aid = assistantIdRef.current;
    if (!cid || !aid) return;
    useChatStore.getState().appendDelta(cid, aid, text);
  }, []);

  const stopFlushTimer = useCallback(() => {
    if (flushTimerRef.current === null) return;
    window.clearInterval(flushTimerRef.current);
    flushTimerRef.current = null;
  }, []);

  const ensureFlushTimer = useCallback(() => {
    if (flushTimerRef.current !== null) return;
    flushTimerRef.current = window.setInterval(flush, FLUSH_INTERVAL_MS);
  }, [flush]);

  const handleDelta = useCallback(
    (text: string) => {
      // 用户已点击停止：丢弃后续到达的 chunk，避免覆盖已停止状态
      if (!text || stoppedRef.current) return;
      renderBufferRef.current += text;
      if (renderBufferRef.current.length >= MAX_BUFFER_CHARS) {
        flush();
        return;
      }
      ensureFlushTimer();
    },
    [ensureFlushTimer, flush]
  );

  const refreshConversation = useCallback(async (cid: string) => {
    try {
      const conversation = await getConversation(cid);
      useChatStore.getState().upsertConversation(conversation);
    } catch {
      // 刷新会话元信息失败不影响消息展示
    }
  }, []);

  const finishStream = useCallback(
    (status: MessageStatus, extra?: Partial<Message>) => {
      // 组件已卸载：只清理本地定时器，不再写全局 store
      if (!mountedRef.current) {
        renderBufferRef.current = "";
        stopFlushTimer();
        return;
      }
      // 终态前必须把尾部文本刷出去，避免最后一段丢失
      flush();
      stopFlushTimer();
      terminalRef.current = true;
      const cid = conversationIdRef.current;
      const aid = assistantIdRef.current;
      if (cid && aid) {
        const state = useChatStore.getState();
        state.setMessageStatus(cid, aid, status, extra);
        if (tempAssistantIdRef.current) {
          state.removeStream(tempAssistantIdRef.current);
        }
        state.removeStream(aid);
      }
      if (cid) {
        void refreshConversation(cid);
      }
    },
    [flush, refreshConversation, stopFlushTimer]
  );

  const buildOptions = useCallback(
    (controller: AbortController): StreamOptions => ({
      signal: controller.signal,
      onMeta: (meta: ChatMeta) => {
        const state = useChatStore.getState();
        const cid = meta.conversationId;
        conversationIdRef.current = cid;

        const tempUserId = tempUserIdRef.current;
        const tempAssistantId = tempAssistantIdRef.current;
        const messages = state.messagesByConversation.get(cid);
        const tempUser = tempUserId ? messages?.get(tempUserId) : undefined;

        if (tempUserId && tempUser) {
          state.removeMessage(cid, tempUserId);
          state.upsertMessage(cid, { ...tempUser, id: meta.userMessageId });
        }
        if (tempAssistantId) {
          const tempAssistant = messages?.get(tempAssistantId);
          state.removeStream(tempAssistantId);
          state.removeMessage(cid, tempAssistantId);
          if (tempAssistant) {
            state.upsertMessage(cid, {
              ...tempAssistant,
              id: meta.assistantMessageId,
            });
          }
        } else {
          state.upsertMessage(cid, {
            id: meta.assistantMessageId,
            conversationId: cid,
            role: "assistant",
            content: "",
            status: "pending",
            createdAt: nowIso(),
          });
        }

        assistantIdRef.current = meta.assistantMessageId;
        state.registerStream({
          assistantMessageId: meta.assistantMessageId,
          conversationId: cid,
          userMessageId: meta.userMessageId,
          abortController: controller,
        });
      },
      onDelta: handleDelta,
      onDone: (result: ChatDone) => {
        finishStream("completed", { finishReason: result.finishReason });
      },
      onError: (error: ChatStreamError) => {
        finishStream("failed", {
          finishReason: error.finishReason,
          error: {
            code: error.code,
            message: error.message,
            retryable: error.retryable,
          },
        });
      },
    }),
    [finishStream, handleDelta]
  );

  const handleTransportError = useCallback(
    (error: unknown) => {
      if (stoppedRef.current) return;

      if (error instanceof DOMException && error.name === "AbortError") {
        finishStream("interrupted", {
          finishReason: "abnormal_interrupt",
          error: {
            code: "ABNORMAL_INTERRUPT",
            message: "生成已中断，可重试",
            retryable: true,
          },
        });
        return;
      }

      if (error instanceof ApiError) {
        const finishReason: FinishReason =
          error.status === 504 ? "timeout" : "upstream_error";
        const message =
          error.status === 429 && error.retryAfter
            ? `${error.message}（${error.retryAfter} 秒后重试）`
            : error.message;
        finishStream("failed", {
          finishReason,
          error: {
            code: error.code === 20001 ? "AUTH_REQUIRED" : String(error.code),
            message,
            retryable: error.status >= 500 || error.status === 409 || error.status === 429,
          },
        });
        return;
      }

      finishStream("interrupted", {
        finishReason: "abnormal_interrupt",
        error: {
          code: "NETWORK_ERROR",
          message: "网络异常，生成已中断",
          retryable: true,
        },
      });
    },
    [finishStream]
  );

  const resetStreamState = useCallback(() => {
    flush();
    stopFlushTimer();
    renderBufferRef.current = "";
    terminalRef.current = false;
    stoppedRef.current = false;
    assistantIdRef.current = null;
    tempAssistantIdRef.current = null;
    tempUserIdRef.current = null;
    clientMessageIdRef.current = null;
  }, [flush, stopFlushTimer]);

  const send = useCallback(
    async (content: string) => {
      const text = content.trim();
      if (!text || startingRef.current) return;
      startingRef.current = true;
      setStarting(true);
      resetStreamState();

      try {
        let cid = conversationIdRef.current;
        if (!cid) {
          const conversation = await createConversation();
          cid = conversation.id;
          conversationIdRef.current = cid;
          const state = useChatStore.getState();
          state.upsertConversation(conversation);
          state.setActiveConversation(cid);
          options.onConversationCreated?.(cid);
        }

        const clientMessageId =
          typeof crypto !== "undefined" && "randomUUID" in crypto
            ? crypto.randomUUID()
            : `${Date.now()}_${Math.random().toString(16).slice(2)}`;
        clientMessageIdRef.current = clientMessageId;

        const tempUserId = `local_u_${clientMessageId}`;
        const tempAssistantId = `local_a_${clientMessageId}`;
        tempUserIdRef.current = tempUserId;
        tempAssistantIdRef.current = tempAssistantId;
        assistantIdRef.current = tempAssistantId;

        const createdAt = nowIso();
        const userMessage: Message = {
          id: tempUserId,
          conversationId: cid,
          role: "user",
          content: text,
          status: "completed",
          createdAt,
          clientMessageId,
        };
        const assistantMessage: Message = {
          id: tempAssistantId,
          conversationId: cid,
          role: "assistant",
          content: "",
          status: "pending",
          createdAt,
        };

        const state = useChatStore.getState();
        state.upsertMessage(cid, userMessage);
        state.upsertMessage(cid, assistantMessage);

        const controller = new AbortController();
        abortRef.current = controller;
        state.registerStream({
          assistantMessageId: tempAssistantId,
          conversationId: cid,
          userMessageId: null,
          abortController: controller,
        });

        await streamMessage(
          cid,
          { clientMessageId, content: text },
          buildOptions(controller)
        );

        if (!terminalRef.current && !stoppedRef.current) {
          finishStream("interrupted", {
            finishReason: "abnormal_interrupt",
            error: {
              code: "ABNORMAL_INTERRUPT",
              message: "生成已中断，可重试",
              retryable: true,
            },
          });
        }
      } catch (error) {
        handleTransportError(error);
      } finally {
        startingRef.current = false;
        setStarting(false);
        abortRef.current = null;
      }
    },
    [buildOptions, finishStream, handleTransportError, options, resetStreamState]
  );

  const retry = useCallback(
    async (userMessageId: string) => {
      const cid = conversationIdRef.current;
      if (!cid || startingRef.current) return;
      startingRef.current = true;
      setStarting(true);
      resetStreamState();

      try {
        const tempAssistantId = `local_a_retry_${Date.now()}`;
        tempAssistantIdRef.current = tempAssistantId;
        assistantIdRef.current = tempAssistantId;

        const state = useChatStore.getState();
        state.upsertMessage(cid, {
          id: tempAssistantId,
          conversationId: cid,
          role: "assistant",
          content: "",
          status: "pending",
          createdAt: nowIso(),
        });

        const controller = new AbortController();
        abortRef.current = controller;
        state.registerStream({
          assistantMessageId: tempAssistantId,
          conversationId: cid,
          userMessageId,
          abortController: controller,
        });

        await retryMessage(userMessageId, buildOptions(controller));

        if (!terminalRef.current && !stoppedRef.current) {
          finishStream("interrupted", {
            finishReason: "abnormal_interrupt",
            error: {
              code: "ABNORMAL_INTERRUPT",
              message: "生成已中断，可重试",
              retryable: true,
            },
          });
        }
      } catch (error) {
        handleTransportError(error);
      } finally {
        startingRef.current = false;
        setStarting(false);
        abortRef.current = null;
      }
    },
    [buildOptions, finishStream, handleTransportError, resetStreamState]
  );

  const stop = useCallback(async () => {
    const cid = conversationIdRef.current;
    const aid = assistantIdRef.current;
    if (!cid || !aid) return;
    stoppedRef.current = true;
    flush();
    stopFlushTimer();

    const state = useChatStore.getState();
    state.setMessageStatus(cid, aid, "canceled", {
      finishReason: "user_canceled",
    });
    if (tempAssistantIdRef.current) {
      state.removeStream(tempAssistantIdRef.current);
    }
    state.removeStream(aid);

    // 先等服务端写入取消标记（最多 2 秒），再中断请求；
    // 即使取消失败也会 abort，服务端最差落 interrupted，不会永久挂起
    if (!aid.startsWith("local_")) {
      await cancelMessage(aid);
    }
    abortRef.current?.abort();
    void refreshConversation(cid);
  }, [flush, refreshConversation, stopFlushTimer]);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      if (flushTimerRef.current !== null) {
        window.clearInterval(flushTimerRef.current);
        flushTimerRef.current = null;
      }
      abortRef.current?.abort();
    };
  }, []);

  return {
    generating: generating || starting,
    send,
    stop,
    retry,
  };
}
