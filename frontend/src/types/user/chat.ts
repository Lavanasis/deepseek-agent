export type MessageRole = "user" | "assistant";

export type MessageStatus =
  | "pending"
  | "generating"
  | "completed"
  | "failed"
  | "canceled"
  | "interrupted";

export type FinishReason =
  | "stop"
  | "length"
  | "user_canceled"
  | "abnormal_interrupt"
  | "upstream_error"
  | "timeout";

export interface MessageError {
  code: string;
  message: string;
  retryable: boolean;
}

export interface Message {
  id: string;
  conversationId: string;
  role: MessageRole;
  content: string;
  status: MessageStatus;
  createdAt: string;
  updatedAt?: string;
  clientMessageId?: string;
  finishReason?: FinishReason;
  error?: MessageError;
}

export interface MessageListResponse {
  items: Message[];
  nextCursor: string | null;
}

export interface SendMessagePayload {
  clientMessageId: string;
  content: string;
}

export interface ChatMeta {
  conversationId: string;
  userMessageId: string;
  assistantMessageId: string;
  model: string;
}

export interface ChatDone {
  messageId: string;
  finishReason: FinishReason;
  usage?: {
    promptTokens: number;
    completionTokens: number;
  };
}

export interface ChatStreamError {
  code: string;
  message: string;
  retryable: boolean;
  finishReason: FinishReason;
}

/** 流式请求回调：api 层只负责解析，状态收敛由 hook 负责。 */
export interface StreamOptions {
  signal: AbortSignal;
  onMeta: (meta: ChatMeta) => void;
  onDelta: (text: string) => void;
  onDone: (result: ChatDone) => void;
  onError: (error: ChatStreamError) => void;
}

export interface ParsedSseEvent {
  event: string;
  data: string;
}

/** 流式对话 Hook 的选项与返回值契约。 */
export interface ChatStreamOptions {
  onConversationCreated?: (conversationId: string) => void;
}

export interface ChatStreamResult {
  generating: boolean;
  send: (content: string) => Promise<void>;
  stop: () => void;
  retry: (userMessageId: string) => Promise<void>;
}
