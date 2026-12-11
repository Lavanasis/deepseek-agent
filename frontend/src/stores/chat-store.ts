import { create } from "zustand";

import type { Conversation } from "@/types/user/conversation";
import type { Message, MessageStatus } from "@/types/user/chat";

/** 运行中的流式会话：只存在内存中，不持久化、不序列化。 */
export interface StreamSession {
  assistantMessageId: string;
  conversationId: string;
  userMessageId: string | null;
  abortController: AbortController;
}

interface ChatState {
  conversations: Map<string, Conversation>;
  messagesByConversation: Map<string, Map<string, Message>>;
  activeConversationId: string | null;
  streamSessions: Map<string, StreamSession>;

  setActiveConversation: (id: string | null) => void;
  replaceConversations: (items: Conversation[]) => void;
  upsertConversation: (conversation: Conversation) => void;
  removeConversation: (id: string) => void;
  replaceMessages: (conversationId: string, messages: Message[]) => void;
  mergeMessages: (conversationId: string, messages: Message[]) => void;
  upsertMessage: (conversationId: string, message: Message) => void;
  removeMessage: (conversationId: string, messageId: string) => void;
  appendDelta: (
    conversationId: string,
    messageId: string,
    text: string
  ) => void;
  setMessageStatus: (
    conversationId: string,
    messageId: string,
    status: MessageStatus,
    extra?: Partial<Message>
  ) => void;
  registerStream: (session: StreamSession) => void;
  removeStream: (assistantMessageId: string) => void;
  clear: () => void;
}

function cloneMessages(
  state: ChatState,
  conversationId: string
): Map<string, Message> {
  return new Map(
    state.messagesByConversation.get(conversationId) ?? []
  );
}

function withMessages(
  state: ChatState,
  conversationId: string,
  messages: Map<string, Message>
) {
  const next = new Map(state.messagesByConversation);
  next.set(conversationId, messages);
  return { messagesByConversation: next };
}

export const useChatStore = create<ChatState>((set) => ({
  conversations: new Map(),
  messagesByConversation: new Map(),
  activeConversationId: null,
  streamSessions: new Map(),

  setActiveConversation: (id) => set({ activeConversationId: id }),

  replaceConversations: (items) =>
    set({ conversations: new Map(items.map((item) => [item.id, item])) }),

  upsertConversation: (conversation) =>
    set((state) => {
      const next = new Map(state.conversations);
      next.set(conversation.id, conversation);
      return { conversations: next };
    }),

  removeConversation: (id) =>
    set((state) => {
      const conversations = new Map(state.conversations);
      conversations.delete(id);
      const messagesByConversation = new Map(state.messagesByConversation);
      messagesByConversation.delete(id);
      return { conversations, messagesByConversation };
    }),

  replaceMessages: (conversationId, messages) =>
    set((state) =>
      withMessages(
        state,
        conversationId,
        new Map(messages.map((item) => [item.id, item]))
      )
    ),

  mergeMessages: (conversationId, messages) =>
    set((state) => {
      const existing = cloneMessages(state, conversationId);
      messages.forEach((item) => existing.set(item.id, item));
      return withMessages(state, conversationId, existing);
    }),

  upsertMessage: (conversationId, message) =>
    set((state) => {
      const messages = cloneMessages(state, conversationId);
      messages.set(message.id, message);
      return withMessages(state, conversationId, messages);
    }),

  removeMessage: (conversationId, messageId) =>
    set((state) => {
      const messages = cloneMessages(state, conversationId);
      messages.delete(messageId);
      return withMessages(state, conversationId, messages);
    }),

  appendDelta: (conversationId, messageId, text) =>
    set((state) => {
      const messages = cloneMessages(state, conversationId);
      const current = messages.get(messageId);
      if (!current) return {};
      messages.set(messageId, {
        ...current,
        content: current.content + text,
        status: current.status === "pending" ? "generating" : current.status,
        updatedAt: new Date().toISOString(),
      });
      return withMessages(state, conversationId, messages);
    }),

  setMessageStatus: (conversationId, messageId, status, extra) =>
    set((state) => {
      const messages = cloneMessages(state, conversationId);
      const current = messages.get(messageId);
      if (!current) return {};
      messages.set(messageId, {
        ...current,
        ...extra,
        status,
        updatedAt: new Date().toISOString(),
      });
      return withMessages(state, conversationId, messages);
    }),

  registerStream: (session) =>
    set((state) => {
      const next = new Map(state.streamSessions);
      next.set(session.assistantMessageId, session);
      return { streamSessions: next };
    }),

  removeStream: (assistantMessageId) =>
    set((state) => {
      const next = new Map(state.streamSessions);
      next.delete(assistantMessageId);
      return { streamSessions: next };
    }),

  clear: () =>
    set({
      conversations: new Map(),
      messagesByConversation: new Map(),
      activeConversationId: null,
      streamSessions: new Map(),
    }),
}));

export function selectConversationList(state: ChatState): Conversation[] {
  return Array.from(state.conversations.values()).sort(
    (a, b) => Date.parse(b.updatedAt) - Date.parse(a.updatedAt)
  );
}

export function selectConversation(
  conversationId: string | null
): (state: ChatState) => Conversation | null {
  return (state) =>
    conversationId ? state.conversations.get(conversationId) ?? null : null;
}

export function selectMessages(
  conversationId: string | null
): (state: ChatState) => Message[] {
  return (state) => {
    if (!conversationId) return [];
    const map = state.messagesByConversation.get(conversationId);
    if (!map) return [];
    return Array.from(map.values()).sort(
      (a, b) => Date.parse(a.createdAt) - Date.parse(b.createdAt)
    );
  };
}

export function selectIsGenerating(
  conversationId: string | null
): (state: ChatState) => boolean {
  return (state) => {
    if (!conversationId) return false;
    for (const session of state.streamSessions.values()) {
      if (session.conversationId === conversationId) return true;
    }
    return false;
  };
}
