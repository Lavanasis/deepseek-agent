import { useCallback, useEffect, useRef, useState } from "react";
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
      const data = await listConversations({ limit: 50 });
      useChatStore.getState().replaceConversations(data.items);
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
  const loadedRef = useRef<string | null>(null);

  const fetchFirstPage = useCallback(async () => {
    if (!conversationId) return;
    setLoading(true);
    setError(null);
    try {
      const data = await listMessages(conversationId, { limit: 30 });
      useChatStore.getState().replaceMessages(conversationId, data.items);
      cursorCache.set(conversationId, data.nextCursor);
      setNextCursor(data.nextCursor);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "历史消息加载失败");
    } finally {
      setLoading(false);
    }
  }, [conversationId]);

  useEffect(() => {
    if (!conversationId) {
      loadedRef.current = null;
      setNextCursor(null);
      return;
    }

    useChatStore.getState().setActiveConversation(conversationId);
    if (loadedRef.current === conversationId) return;
    loadedRef.current = conversationId;

    // 已有缓存（含刚创建的乐观消息）时不再覆盖，避免打断正在流式生成的消息
    if (useChatStore.getState().messagesByConversation.has(conversationId)) {
      setNextCursor(cursorCache.get(conversationId) ?? null);
      return;
    }

    let cancelled = false;
    setLoading(true);
    setError(null);

    listMessages(conversationId, { limit: 30 })
      .then((data) => {
        if (cancelled) return;
        useChatStore.getState().replaceMessages(conversationId, data.items);
        cursorCache.set(conversationId, data.nextCursor);
        setNextCursor(data.nextCursor);
      })
      .catch((cause) => {
        if (cancelled) return;
        setError(cause instanceof Error ? cause.message : "历史消息加载失败");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [conversationId]);

  const loadMore = useCallback(async () => {
    if (!conversationId || !nextCursor || loadingMore) return;
    setLoadingMore(true);
    try {
      const data = await listMessages(conversationId, {
        cursor: nextCursor,
        limit: 30,
      });
      useChatStore.getState().mergeMessages(conversationId, data.items);
      cursorCache.set(conversationId, data.nextCursor);
      setNextCursor(data.nextCursor);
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
