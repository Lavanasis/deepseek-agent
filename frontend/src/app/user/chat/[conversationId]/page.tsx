import type { Metadata } from "next";

import { ChatView } from "@/features/user/chat/chat-view";

export const metadata: Metadata = {
  title: "对话",
};

export default async function ConversationPage({
  params,
}: {
  params: Promise<{ conversationId: string }>;
}) {
  const { conversationId } = await params;
  return <ChatView conversationId={conversationId} />;
}
