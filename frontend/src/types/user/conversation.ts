export interface Conversation {
  id: string;
  title: string;
  messageCount: number;
  createdAt: string;
  updatedAt: string;
}

export interface ConversationListResponse {
  items: Conversation[];
  nextCursor: string | null;
}
