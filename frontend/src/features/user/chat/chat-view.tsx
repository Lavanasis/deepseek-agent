"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  ImageIcon,
  MessageSquarePlus,
  ScanFace,
  Sparkles,
  Video,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Composer } from "@/features/user/chat/composer";
import { MessageList } from "@/features/user/chat/message-list";
import { useDraftStore } from "@/features/user/chat/draft-store";
import { useChatStream } from "@/features/user/chat/hooks/use-chat-stream";
import { useConversationMessages } from "@/features/user/chat/hooks/use-conversations";
import { useChatStore, selectConversation } from "@/stores/chat-store";

const examples = [
  {
    icon: ImageIcon,
    title: "照片换脸怎么判断",
    prompt: "怎么判断一张照片是否被换脸？",
  },
  {
    icon: Video,
    title: "视频伪造的线索",
    prompt: "视频深度伪造通常有哪些破绽？",
  },
  {
    icon: Sparkles,
    title: "检测阈值怎么设置",
    prompt: "内容审核场景下，检测阈值设置多少比较合适？",
  },
];

export function ChatView({ conversationId }: { conversationId?: string }) {
  const [activeId, setActiveId] = useState<string | null>(
    conversationId ?? null
  );

  useEffect(() => {
    setActiveId(conversationId ?? null);
  }, [conversationId]);

  const conversation = useChatStore(selectConversation(activeId));
  const draftKey = activeId ?? "new";
  const draft = useDraftStore((state) => state.drafts[draftKey] ?? "");
  const setDraft = useDraftStore((state) => state.setDraft);
  const clearDraft = useDraftStore((state) => state.clearDraft);

  const {
    messages,
    loading,
    error,
    hasMore,
    loadMore,
    loadingMore,
    reload,
  } = useConversationMessages(activeId);

  const handleConversationCreated = useCallback((id: string) => {
    setActiveId(id);
    if (typeof window !== "undefined") {
      window.history.replaceState(null, "", `/user/chat/${id}`);
    }
  }, []);

  const { generating, send, stop, retry } = useChatStream(activeId, {
    onConversationCreated: handleConversationCreated,
  });

  const handleSend = useCallback(() => {
    const content = draft.trim();
    if (!content) return;
    clearDraft(draftKey);
    void send(content);
  }, [clearDraft, draft, draftKey, send]);

  const handleRetry = useCallback(
    (userMessageId: string) => {
      void retry(userMessageId);
    },
    [retry]
  );

  const isEmpty = messages.length === 0 && !loading && !error;

  return (
    <div className="flex h-full min-h-0 flex-col bg-background">
      <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-border/70 bg-card/70 px-4 backdrop-blur sm:px-6">
        <div className="flex min-w-0 items-center gap-2.5">
          <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
            <ScanFace className="size-4" />
          </span>
          <div className="min-w-0">
            <h1 className="truncate text-sm font-semibold">
              {conversation?.title ?? "新对话"}
            </h1>
            <p className="hidden truncate text-xs text-muted-foreground sm:block">
              纯文字对话 · 检测能力将在下一阶段开放
            </p>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <Badge variant="outline" className="hidden sm:inline-flex">
            文字对话
          </Badge>
          <Button asChild variant="outline" size="sm" className="gap-1.5">
            <Link href="/user/chat">
              <MessageSquarePlus className="size-3.5" />
              <span className="hidden sm:inline">新对话</span>
            </Link>
          </Button>
        </div>
      </header>

      {isEmpty ? (
        <div className="thin-scrollbar flex-1 overflow-y-auto">
          <div className="mx-auto flex min-h-full w-full max-w-3xl flex-col items-center justify-center px-6 py-12 text-center">
            <span className="flex size-14 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-500 to-violet-600 text-white shadow-lg shadow-indigo-500/25">
              <ScanFace className="size-7" />
            </span>
            <h2 className="mt-5 text-xl font-semibold tracking-tight">
              有什么可以帮你的？
            </h2>
            <p className="mt-2 max-w-md text-sm leading-relaxed text-muted-foreground">
              我可以解答人脸伪造检测、图像与视频鉴伪的原理和判断思路。
              当前版本只提供文字对话，暂不支持上传图片或视频。
            </p>
            <div className="mt-8 grid w-full gap-3 sm:grid-cols-3">
              {examples.map((example) => (
                <button
                  key={example.title}
                  type="button"
                  onClick={() => setDraft(draftKey, example.prompt)}
                  className="group rounded-xl border border-border/80 bg-card p-4 text-left shadow-sm transition-all hover:-translate-y-0.5 hover:border-primary/30 hover:shadow-md"
                >
                  <example.icon className="size-4 text-primary" />
                  <p className="mt-3 text-sm font-medium">{example.title}</p>
                  <p className="mt-1.5 line-clamp-2 text-xs leading-relaxed text-muted-foreground">
                    {example.prompt}
                  </p>
                </button>
              ))}
            </div>
          </div>
        </div>
      ) : (
        <MessageList
          messages={messages}
          loading={loading}
          error={error}
          hasMore={hasMore}
          loadingMore={loadingMore}
          onLoadMore={loadMore}
          onRetry={handleRetry}
          onReload={reload}
        />
      )}

      <Composer
        value={draft}
        onValueChange={(value) => setDraft(draftKey, value)}
        onSend={handleSend}
        onStop={stop}
        generating={generating}
      />
    </div>
  );
}
