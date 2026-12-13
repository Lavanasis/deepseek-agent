export interface Conversation {
  id: string;
  title: string;
  messageCount: number;
  caseId?: string | null;
  createdAt: string;
  updatedAt: string;
}
