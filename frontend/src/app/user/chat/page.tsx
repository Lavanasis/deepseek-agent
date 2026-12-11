import type { Metadata } from "next";

import { ChatView } from "@/features/user/chat/chat-view";

export const metadata: Metadata = {
  title: "新对话",
};

export default function NewChatPage() {
  return <ChatView />;
}
