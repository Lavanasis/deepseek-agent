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
  mediaId?: string | null;
  /** 乐观消息的本地预览地址：上传完成后由 mediaId 取代。 */
  mediaPreviewUrl?: string | null;
  caseId?: string | null;
  finishReason?: FinishReason;
  error?: MessageError;
}

export interface SendMessagePayload {
  clientMessageId: string;
  content: string;
  mediaId?: string;
}

/** 首条 `message` 事件：本次生成涉及的消息与会话。 */
export interface ChatStart {
  conversationId: string;
  userMessageId: string;
  messageId: string;
  model: string;
  contextTruncated?: boolean;
  caseId?: string | null;
}

/** 增量 `message` 事件。 */
export interface ChatDelta {
  messageId: string;
  text: string;
}

/** `done` 事件：终态与结束原因。 */
export interface ChatDone {
  messageId: string;
  finishReason: FinishReason;
  usage?: {
    promptTokens: number;
    completionTokens: number;
  };
}

/** `error` 事件的 data 结构。 */
export interface ChatErrorPayload {
  error: {
    code: string;
    message: string;
    details?: {
      retryable?: boolean;
      finishReason?: FinishReason;
    };
  };
}

/** 流式请求回调：api 层只负责解析，状态收敛由 hook 负责。 */
export interface StreamOptions {
  signal: AbortSignal;
  onStart: (start: ChatStart) => void;
  onDelta: (text: string) => void;
  onDone: (result: ChatDone) => void;
  onError: (payload: ChatErrorPayload) => void;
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
  contextTruncated: boolean;
  cooldownSeconds: number;
  send: (
    content: string,
    options?: { mediaId?: string; file?: File }
  ) => Promise<void>;
  stop: () => void;
  retry: (userMessageId: string) => Promise<void>;
}
