"use client";

import { useCallback, useState } from "react";
import { MessageSquareText } from "lucide-react";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Composer } from "@/features/user/chat/composer";
import { MessageList } from "@/features/user/chat/message-list";
import { useChatStream } from "@/features/user/chat/hooks/use-chat-stream";
import { useConversationMessages } from "@/features/user/chat/hooks/use-conversations";

/** 报告页追问面板：复用现有消息列表与流式能力，回答受 case 证据约束。 */
export function CaseChatPanel({
  conversationId,
  suggestedQuestions = [],
}: {
  conversationId: string;
  suggestedQuestions?: string[];
}) {
  const [draft, setDraft] = useState("");
  const {
    messages,
    loading,
    error,
    hasMore,
    loadMore,
    loadingMore,
    reload,
  } = useConversationMessages(conversationId);
  const { generating, cooldownSeconds, send, stop, retry } =
    useChatStream(conversationId);

  const handleSend = useCallback(() => {
    const content = draft.trim();
    if (!content) return;
    setDraft("");
    void send(content);
  }, [draft, send]);

  const handleRetry = useCallback(
    (userMessageId: string) => {
      void retry(userMessageId);
    },
    [retry]
  );

  const empty = messages.length === 0 && !loading && !error;

  return (
    <Card className="flex min-h-0 flex-col">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <MessageSquareText className="size-4" />
          基于证据追问
        </CardTitle>
        <CardDescription>
          回答只引用当前检测的证据；需要检测新内容，请点击左侧「+ 新对话」后上传。
        </CardDescription>
      </CardHeader>
      <CardContent className="flex min-h-0 flex-col p-0">
        <div className="flex h-[300px] min-h-0 flex-col sm:h-[360px]">
          {empty ? (
            <div className="flex flex-1 flex-col items-center justify-center gap-3 px-6 text-center">
              <p className="text-sm leading-relaxed text-muted-foreground">
                可以基于当前检测证据提问
              </p>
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
        </div>
        {suggestedQuestions.length > 0 && (
          <div className="border-t border-border/70 px-4 py-3">
            <p className="mb-2 text-[11px] text-muted-foreground">
              你可以这样问
            </p>
            <div className="flex flex-wrap gap-2">
              {suggestedQuestions.map((question) => (
                <Button
                  key={question}
                  variant="outline"
                  size="sm"
                  disabled={generating}
                  onClick={() => void send(question)}
                >
                  {question}
                </Button>
              ))}
            </div>
          </div>
        )}
        <Composer
          value={draft}
          onValueChange={setDraft}
          onSend={handleSend}
          onStop={stop}
          generating={generating}
          cooldownSeconds={cooldownSeconds}
          mediaDisabledReason="当前对话已有检测任务，请新建对话后上传"
        />
      </CardContent>
    </Card>
  );
}
