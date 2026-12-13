import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError } from "@/api/client";
import { retryMessage, stopMessage, streamMessage } from "@/api/user/chat";
import { createConversation, getConversation } from "@/api/user/conversations";
import { uploadImage } from "@/api/user/media";
import { useChatStore, selectIsGenerating } from "@/stores/chat-store";
import type {
  ChatDone,
  ChatErrorPayload,
  ChatStart,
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
  const [contextTruncated, setContextTruncated] = useState(false);
  const [cooldownUntil, setCooldownUntil] = useState(0);
  const [cooldownSeconds, setCooldownSeconds] = useState(0);

  const renderBufferRef = useRef("");
  const flushTimerRef = useRef<number | null>(null);
  const previewUrlRef = useRef<string | null>(null);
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
  const cooldownUntilRef = useRef(0);

  useEffect(() => {
    conversationIdRef.current = conversationId;
  }, [conversationId]);

  // 429/409 后的发送冷却倒计时
  useEffect(() => {
    if (!cooldownUntil) {
      setCooldownSeconds(0);
      return;
    }
    const update = () => {
      const remaining = Math.max(
        0,
        Math.ceil((cooldownUntil - Date.now()) / 1000)
      );
      setCooldownSeconds(remaining);
      if (remaining === 0) {
        cooldownUntilRef.current = 0;
        setCooldownUntil(0);
      }
    };
    update();
    const timer = window.setInterval(update, 500);
    return () => window.clearInterval(timer);
  }, [cooldownUntil]);

  const applyCooldown = useCallback((seconds: number) => {
    const until = Date.now() + seconds * 1000;
    cooldownUntilRef.current = until;
    setCooldownUntil(until);
  }, []);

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
      onStart: (start: ChatStart) => {
        const state = useChatStore.getState();
        const cid = start.conversationId;
        conversationIdRef.current = cid;
        setContextTruncated(Boolean(start.contextTruncated));

        const tempUserId = tempUserIdRef.current;
        const tempAssistantId = tempAssistantIdRef.current;
        const messages = state.messagesByConversation.get(cid);
        const tempUser = tempUserId ? messages?.get(tempUserId) : undefined;

        if (tempUserId && tempUser) {
          state.removeMessage(cid, tempUserId);
          state.upsertMessage(cid, { ...tempUser, id: start.userMessageId });
        }
        if (tempAssistantId) {
          const tempAssistant = messages?.get(tempAssistantId);
          state.removeStream(tempAssistantId);
          state.removeMessage(cid, tempAssistantId);
          if (tempAssistant) {
            state.upsertMessage(cid, {
              ...tempAssistant,
              id: start.messageId,
              caseId: start.caseId ?? null,
            });
          }
        } else {
          state.upsertMessage(cid, {
            id: start.messageId,
            conversationId: cid,
            role: "assistant",
            content: "",
            status: "pending",
            createdAt: nowIso(),
            caseId: start.caseId ?? null,
          });
        }

        assistantIdRef.current = start.messageId;
        state.registerStream({
          assistantMessageId: start.messageId,
          conversationId: cid,
          userMessageId: start.userMessageId,
          abortController: controller,
        });
      },
      onDelta: handleDelta,
      onDone: (result: ChatDone) => {
        finishStream("completed", { finishReason: result.finishReason });
      },
      onError: (payload: ChatErrorPayload) => {
        const { code, message, details } = payload.error;
        finishStream("failed", {
          finishReason: details?.finishReason ?? "upstream_error",
          error: {
            code,
            message,
            retryable: Boolean(details?.retryable),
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
        // 429 按 Retry-After 冷却；409 表示已有生成中消息，短暂禁用发送
        if (error.status === 429) {
          const retryAfter = Number(error.retryAfter ?? "");
          applyCooldown(
            Number.isFinite(retryAfter) && retryAfter > 0 ? retryAfter : 5
          );
        } else if (error.status === 409) {
          applyCooldown(3);
        }
        const finishReason: FinishReason =
          error.status === 504 ? "timeout" : "upstream_error";
        const message =
          error.status === 429 && error.retryAfter
            ? `${error.message}（${error.retryAfter} 秒后重试）`
            : error.message;
        finishStream("failed", {
          finishReason,
          error: {
            code: error.code,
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
    [applyCooldown, finishStream]
  );

  const revokePreview = useCallback(() => {
    if (previewUrlRef.current === null) return;
    URL.revokeObjectURL(previewUrlRef.current);
    previewUrlRef.current = null;
  }, []);

  const resetStreamState = useCallback(() => {
    flush();
    stopFlushTimer();
    revokePreview();
    renderBufferRef.current = "";
    terminalRef.current = false;
    stoppedRef.current = false;
    assistantIdRef.current = null;
    tempAssistantIdRef.current = null;
    tempUserIdRef.current = null;
    clientMessageIdRef.current = null;
    setContextTruncated(false);
  }, [flush, revokePreview, stopFlushTimer]);

  const send = useCallback(
    async (content: string, sendOptions?: { mediaId?: string; file?: File }) => {
      const text = content.trim();
      if (
        (!text && !sendOptions?.mediaId && !sendOptions?.file) ||
        startingRef.current ||
        cooldownUntilRef.current > Date.now()
      ) {
        return;
      }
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

        // 有图片时先用本地预览地址占位，上传成功后再替换为 mediaId
        const previewUrl = sendOptions?.file
          ? URL.createObjectURL(sendOptions.file)
          : null;
        previewUrlRef.current = previewUrl;

        const createdAt = nowIso();
        const userMessage: Message = {
          id: tempUserId,
          conversationId: cid,
          role: "user",
          content: text,
          status: "completed",
          createdAt,
          clientMessageId,
          mediaId: sendOptions?.mediaId ?? null,
          mediaPreviewUrl: previewUrl,
        };
        const assistantMessage: Message = {
          id: tempAssistantId,
          conversationId: cid,
          role: "assistant",
          content: "",
          status: "pending",
          createdAt,
        };

        // 乐观消息先落库到 store：点击发送后立刻展示用户消息与「思考中」占位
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

        let mediaId = sendOptions?.mediaId;
        if (sendOptions?.file) {
          try {
            const media = await uploadImage(sendOptions.file);
            mediaId = media.id;
            const current = useChatStore
              .getState()
              .messagesByConversation.get(cid)
              ?.get(tempUserId);
            if (current) {
              useChatStore.getState().upsertMessage(cid, {
                ...current,
                mediaId,
                mediaPreviewUrl: null,
              });
            }
            revokePreview();
          } catch (cause) {
            const current = useChatStore
              .getState()
              .messagesByConversation.get(cid)
              ?.get(tempUserId);
            if (current) {
              useChatStore.getState().upsertMessage(cid, {
                ...current,
                mediaPreviewUrl: null,
              });
            }
            revokePreview();
            finishStream("failed", {
              finishReason: "upstream_error",
              error: {
                code: "UPLOAD_FAILED",
                message:
                  cause instanceof Error ? cause.message : "图片上传失败，请重试",
                retryable: true,
              },
            });
            return;
          }
        }

        // 上传期间被停止或页面已卸载：不再发起后端生成
        if (stoppedRef.current || !mountedRef.current) return;

        await streamMessage(
          cid,
          {
            clientMessageId,
            content: text,
            mediaId,
          },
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
    [
      buildOptions,
      finishStream,
      handleTransportError,
      options,
      resetStreamState,
      revokePreview,
    ]
  );

  const retry = useCallback(
    async (userMessageId: string) => {
      const cid = conversationIdRef.current;
      if (!cid || startingRef.current || cooldownUntilRef.current > Date.now()) {
        return;
      }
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

    // 先等服务端写入停止标记（最多 2 秒），再中断请求；
    // 即使停止失败也会 abort，服务端最差落 interrupted，不会永久挂起
    if (!aid.startsWith("local_")) {
      await stopMessage(aid);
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
      if (previewUrlRef.current !== null) {
        URL.revokeObjectURL(previewUrlRef.current);
        previewUrlRef.current = null;
      }
      abortRef.current?.abort();
    };
  }, []);

  return {
    generating: generating || starting,
    contextTruncated,
    cooldownSeconds,
    send,
    stop,
    retry,
  };
}
