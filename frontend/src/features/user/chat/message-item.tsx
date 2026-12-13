"use client";

import Image from "next/image";
import Link from "next/link";
import {
  AlertCircle,
  CircleSlash,
  FileText,
  RotateCcw,
  ScanFace,
  Square,
} from "lucide-react";

import { mediaContentUrl } from "@/api/user/media";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { Markdown } from "@/components/shared/markdown";
import { cn, formatRelativeTime } from "@/lib/utils";
import type { Message } from "@/types/user/chat";

function AssistantAvatar() {
  return (
    <span className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-violet-600 text-white shadow-sm">
      <ScanFace className="size-4" />
    </span>
  );
}

function ThinkingDots() {
  return (
    <span className="flex items-center gap-1 text-muted-foreground">
      正在思考
      <span className="inline-flex gap-0.5">
        <span className="size-1 animate-bounce rounded-full bg-muted-foreground [animation-delay:-0.2s] motion-reduce:animate-none" />
        <span className="size-1 animate-bounce rounded-full bg-muted-foreground [animation-delay:-0.1s] motion-reduce:animate-none" />
        <span className="size-1 animate-bounce rounded-full bg-muted-foreground motion-reduce:animate-none" />
      </span>
    </span>
  );
}

function RetryButton({ onClick, label }: { onClick: () => void; label: string }) {
  return (
    <Button variant="outline" size="sm" className="w-fit gap-1.5" onClick={onClick}>
      <RotateCcw className="size-3.5" />
      {label}
    </Button>
  );
}

function AssistantContent({
  message,
  onRetry,
}: {
  message: Message;
  onRetry?: () => void;
}) {
  const retryable = Boolean(onRetry) && !message.caseId;

  if (message.status === "pending") {
    return (
      <span className="flex items-center gap-1 text-muted-foreground">
        <ThinkingDots />
      </span>
    );
  }

  if (message.status === "generating") {
    return (
      <div className="whitespace-pre-wrap break-words">
        {message.content || <ThinkingDots />}
        <span className="ml-0.5 inline-block h-4 w-0.5 translate-y-0.5 animate-pulse bg-primary motion-reduce:animate-none" />
      </div>
    );
  }

  const isPlain = message.status === "completed";

  return (
    <div className="space-y-2.5">
      {message.content ? (
        isPlain ? (
          <Markdown content={message.content} />
        ) : (
          <div className="whitespace-pre-wrap break-words">{message.content}</div>
        )
      ) : null}

      {message.status === "failed" && (
        <div className="flex flex-col gap-2 border-t border-border/70 pt-2.5 text-sm">
          <span className="flex items-start gap-1.5 text-destructive">
            <AlertCircle className="mt-0.5 size-4 shrink-0" />
            <span>{message.error?.message ?? "生成失败，请重试"}</span>
          </span>
          {retryable && <RetryButton onClick={onRetry!} label="重试" />}
        </div>
      )}

      {message.status === "canceled" && (
        <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
          <span className="flex items-center gap-1.5">
            <Square className="size-3 fill-current" />
            已停止生成
          </span>
          {retryable && <RetryButton onClick={onRetry!} label="重新生成" />}
        </div>
      )}

      {message.status === "interrupted" && (
        <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
          <span className="flex items-center gap-1.5">
            <CircleSlash className="size-3.5" />
            {retryable ? "生成已中断，可重试" : "检测已中断，请重新发起"}
          </span>
          {retryable && <RetryButton onClick={onRetry!} label="重试" />}
        </div>
      )}

      {message.status === "completed" && message.finishReason === "length" && (
        <p className="text-xs text-muted-foreground">回答被截断，可以继续追问。</p>
      )}

      {message.caseId && message.status === "completed" && (
        <Button asChild variant="outline" size="sm" className="w-fit gap-1.5">
          <Link href={`/user/cases/${message.caseId}`}>
            <FileText className="size-3.5" />
            查看报告
          </Link>
        </Button>
      )}
    </div>
  );
}

export function MessageItem({
  message,
  onRetry,
}: {
  message: Message;
  onRetry?: () => void;
}) {
  const isUser = message.role === "user";
  // 上传中先用本地预览地址占位，上传成功后切换为服务端媒体地址
  const imageSrc = message.mediaId
    ? mediaContentUrl(message.mediaId)
    : message.mediaPreviewUrl ?? null;

  return (
    <div
      className={cn(
        "flex items-start gap-3",
        isUser ? "flex-row-reverse" : "flex-row"
      )}
    >
      {isUser ? (
        <Avatar className="mt-0.5 size-8 shrink-0">
          <AvatarFallback>我</AvatarFallback>
        </Avatar>
      ) : (
        <AssistantAvatar />
      )}

      <div
        className={cn(
          "flex min-w-0 max-w-[86%] flex-col gap-1.5",
          isUser ? "items-end" : "items-start"
        )}
      >
        <div
          className={cn(
            "rounded-2xl px-4 py-3 text-sm leading-relaxed shadow-sm",
            isUser
              ? "rounded-tr-sm bg-primary text-primary-foreground"
              : "rounded-tl-sm border border-border/80 bg-card text-card-foreground"
          )}
          aria-live={message.role === "assistant" ? "polite" : undefined}
        >
          {isUser ? (
            <div className="space-y-2">
              {imageSrc && (
                <Image
                  src={imageSrc}
                  alt="上传图片"
                  width={240}
                  height={180}
                  unoptimized
                  className="h-auto max-h-48 w-60 max-w-full rounded-lg object-contain"
                />
              )}
              {message.content && (
                <p className="whitespace-pre-wrap break-words">
                  {message.content}
                </p>
              )}
            </div>
          ) : (
            <AssistantContent message={message} onRetry={onRetry} />
          )}
        </div>

        <span className="px-1 text-[11px] text-muted-foreground">
          {formatRelativeTime(message.createdAt)}
        </span>
      </div>
    </div>
  );
}
