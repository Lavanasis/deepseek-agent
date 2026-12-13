"use client";

import { useCallback, useEffect, useState } from "react";
import { ImageIcon, ScanFace, Sparkles, Video } from "lucide-react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { getConversation } from "@/api/user/conversations";
import { Composer } from "@/features/user/chat/composer";
import { MessageList } from "@/features/user/chat/message-list";
import { useDraftStore } from "@/features/user/chat/draft-store";
import { useChatStream } from "@/features/user/chat/hooks/use-chat-stream";
import { useConversationMessages } from "@/features/user/chat/hooks/use-conversations";
import { useChatStore, selectConversation } from "@/stores/chat-store";

const ALLOWED_IMAGE_TYPES = ["image/jpeg", "image/png", "image/webp"];
const MAX_IMAGE_BYTES = 10 * 1024 * 1024;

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
  const [pendingMedia, setPendingMedia] = useState<{
    file: File;
    url: string;
    name: string;
  } | null>(null);

  useEffect(() => {
    return () => {
      if (pendingMedia) URL.revokeObjectURL(pendingMedia.url);
    };
  }, [pendingMedia]);

  // 刷新会话元信息，保证 caseId / 标题在移动端（侧栏未挂载）也可用
  useEffect(() => {
    if (!activeId) return;
    let cancelled = false;
    getConversation(activeId)
      .then((item) => {
        if (!cancelled) useChatStore.getState().upsertConversation(item);
      })
      .catch(() => {
        // 元信息刷新失败不影响消息展示
      });
    return () => {
      cancelled = true;
    };
  }, [activeId]);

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

  const { generating, contextTruncated, cooldownSeconds, send, stop, retry } =
    useChatStream(activeId, {
      onConversationCreated: handleConversationCreated,
    });

  const handlePickMedia = useCallback(
    (file: File) => {
      if (conversation?.caseId) {
        toast.warning("当前对话已有检测任务，请点击左侧「+ 新对话」后再上传");
        return;
      }
      if (file.type.startsWith("video/")) {
        toast.info("视频检测将在后续版本开放，当前请先上传图片");
        return;
      }
      if (!ALLOWED_IMAGE_TYPES.includes(file.type)) {
        toast.error("仅支持 jpg / png / webp 图片");
        return;
      }
      if (file.size > MAX_IMAGE_BYTES) {
        toast.error("图片不能超过 10 MB");
        return;
      }
      setPendingMedia({
        file,
        url: URL.createObjectURL(file),
        name: file.name,
      });
    },
    [conversation?.caseId]
  );

  const handleRemoveMedia = useCallback(() => {
    setPendingMedia(null);
  }, []);

  const handleSend = useCallback(() => {
    const content = draft.trim();
    if (!content && !pendingMedia) return;

    // 点击发送即先渲染用户消息与「思考中」占位，上传与检测在后台继续
    const file = pendingMedia?.file;
    clearDraft(draftKey);
    setPendingMedia(null);
    void send(content, file ? { file } : undefined);
  }, [clearDraft, draft, draftKey, pendingMedia, send]);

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
              文字对话 · 可上传图片进行检测
            </p>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <Badge variant="outline" className="hidden sm:inline-flex">
            图片检测
          </Badge>
        </div>
      </header>

      {contextTruncated && (
        <div className="shrink-0 border-b border-amber-200 bg-amber-50 px-4 py-2 text-center text-xs text-amber-700">
          历史对话较长，本次仅携带最近上下文；如需完整回顾，建议开启新对话。
        </div>
      )}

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
              也可以点击输入框左侧的图片按钮，上传图片开始检测。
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
        cooldownSeconds={cooldownSeconds}
        onPickMedia={handlePickMedia}
        mediaDisabledReason={
          conversation?.caseId
            ? "当前对话已有检测任务，请新建对话后上传"
            : undefined
        }
        pendingMedia={
          pendingMedia
            ? { url: pendingMedia.url, name: pendingMedia.name }
            : null
        }
        onRemoveMedia={handleRemoveMedia}
      />
    </div>
  );
}
