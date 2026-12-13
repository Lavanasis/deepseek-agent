import { useCallback, useEffect, useState } from "react";
import { useShallow } from "zustand/react/shallow";

import { listMessages } from "@/api/user/chat";
import {
  deleteConversation,
  listConversations,
  renameConversation,
} from "@/api/user/conversations";
import { useChatStore, selectConversationList, selectMessages } from "@/stores/chat-store";

/** 会话级游标缓存：切换会话后仍可继续向上加载更早历史。 */
const cursorCache = new Map<string, string | null>();

export function useConversationList() {
  const conversations = useChatStore(useShallow(selectConversationList));
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const page = await listConversations({ limit: 50 });
      useChatStore.getState().replaceConversations(page.data);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "会话列表加载失败");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const rename = useCallback(async (id: string, title: string) => {
    const conversation = await renameConversation(id, title);
    useChatStore.getState().upsertConversation(conversation);
  }, []);

  const remove = useCallback(async (id: string) => {
    await deleteConversation(id);
    useChatStore.getState().removeConversation(id);
    if (useChatStore.getState().activeConversationId === id) {
      useChatStore.getState().setActiveConversation(null);
    }
  }, []);

  return {
    conversations,
    loading,
    error,
    reload: load,
    rename,
    remove,
  };
}

export function useConversationMessages(conversationId: string | null) {
  const messages = useChatStore(useShallow(selectMessages(conversationId)));
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [loadingMore, setLoadingMore] = useState(false);

  const fetchFirstPage = useCallback(async () => {
    if (!conversationId) return;
    setLoading(true);
    setError(null);
    try {
      const page = await listMessages(conversationId, { limit: 30 });
      useChatStore.getState().mergeMessages(conversationId, page.data);
      cursorCache.set(conversationId, page.meta.nextCursor);
      setNextCursor(page.meta.nextCursor);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "历史消息加载失败");
    } finally {
      setLoading(false);
    }
  }, [conversationId]);

  useEffect(() => {
    if (!conversationId) {
      setLoading(false);
      setNextCursor(null);
      return;
    }

    useChatStore.getState().setActiveConversation(conversationId);

    const state = useChatStore.getState();
    const cached = state.messagesByConversation.get(conversationId);
    const hasCache = Boolean(cached && cached.size > 0);

    if (hasCache && cached) {
      // 已有缓存直接渲染，绝不能再停在骨架屏
      setLoading(false);
      setError(null);
      setNextCursor(cursorCache.get(conversationId) ?? null);

      const streamingLocally = Array.from(state.streamSessions.values()).some(
        (session) => session.conversationId === conversationId
      );
      const hasLocalPending = Array.from(cached.keys()).some((id) =>
        id.startsWith("local_")
      );
      const hasUnsettled = Array.from(cached.values()).some(
        (item) =>
          item.role === "assistant" &&
          (item.status === "pending" || item.status === "generating")
      );

      // 离开页面期间检测/生成可能已在后台收敛，回填终态避免一直停在「思考中」
      if (!streamingLocally && !hasLocalPending && hasUnsettled) {
        listMessages(conversationId, { limit: 30 })
          .then((page) => {
            useChatStore.getState().mergeMessages(conversationId, page.data);
            cursorCache.set(conversationId, page.meta.nextCursor);
          })
          .catch(() => {
            // 终态回填失败时保持现有缓存
          });
      }
      return;
    }

    // 无缓存时拉取首屏。请求不随卸载取消，避免 StrictMode 二次挂载丢失数据
    let active = true;
    setLoading(true);
    setError(null);

    listMessages(conversationId, { limit: 30 })
      .then((page) => {
        useChatStore.getState().mergeMessages(conversationId, page.data);
        cursorCache.set(conversationId, page.meta.nextCursor);
        if (active) setNextCursor(page.meta.nextCursor);
      })
      .catch((cause) => {
        if (!active) return;
        setError(cause instanceof Error ? cause.message : "历史消息加载失败");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [conversationId]);

  const loadMore = useCallback(async () => {
    if (!conversationId || !nextCursor || loadingMore) return;
    setLoadingMore(true);
    try {
      const page = await listMessages(conversationId, {
        cursor: nextCursor,
        limit: 30,
      });
      useChatStore.getState().mergeMessages(conversationId, page.data);
      cursorCache.set(conversationId, page.meta.nextCursor);
      setNextCursor(page.meta.nextCursor);
    } catch {
      // 加载更早历史失败时保持当前内容，不打断阅读
    } finally {
      setLoadingMore(false);
    }
  }, [conversationId, nextCursor, loadingMore]);

  return {
    messages,
    loading,
    error,
    hasMore: Boolean(nextCursor),
    loadMore,
    loadingMore,
    reload: fetchFirstPage,
  };
}
