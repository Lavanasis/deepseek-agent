"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useVirtualizer } from "@tanstack/react-virtual";
import { ArrowDown, RotateCcw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { MessageItem } from "@/features/user/chat/message-item";
import type { Message } from "@/types/user/chat";

const AUTO_STICK_DISTANCE = 96;
const LOAD_MORE_THRESHOLD = 80;
const VIRTUAL_THRESHOLD = 50;

interface MessageListProps {
  messages: Message[];
  loading?: boolean;
  error?: string | null;
  hasMore?: boolean;
  loadingMore?: boolean;
  onLoadMore?: () => void;
  onRetry?: (userMessageId: string) => void;
  onReload?: () => void;
}

function MessageSkeleton() {
  return (
    <div className="space-y-6">
      {[0, 1, 2].map((index) => (
        <div
          key={index}
          className={index % 2 === 0 ? "flex items-start gap-3" : "flex flex-row-reverse items-start gap-3"}
        >
          <Skeleton className="size-8 shrink-0 rounded-full" />
          <div className="w-full max-w-[70%] space-y-2">
            <Skeleton className="h-4 w-3/4" />
            <Skeleton className="h-4 w-1/2" />
          </div>
        </div>
      ))}
    </div>
  );
}

export function MessageList({
  messages,
  loading = false,
  error = null,
  hasMore = false,
  loadingMore = false,
  onLoadMore,
  onRetry,
  onReload,
}: MessageListProps) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const stickRef = useRef(true);
  const preserveDistanceRef = useRef<number | null>(null);
  const [showJump, setShowJump] = useState(false);

  const retryTargets = useMemo(() => {
    const targets = new Map<string, string>();
    let lastUserId: string | null = null;
    for (const message of messages) {
      if (message.role === "user") {
        // 本地临时消息尚未落库，不能作为重试目标
        lastUserId = message.id.startsWith("local_") ? null : message.id;
      } else if (lastUserId) {
        targets.set(message.id, lastUserId);
      }
    }
    return targets;
  }, [messages]);

  const streaming = messages.some(
    (message) => message.status === "pending" || message.status === "generating"
  );
  const useVirtual = messages.length >= VIRTUAL_THRESHOLD && !streaming;

  const virtualizer = useVirtualizer({
    count: messages.length,
    getScrollElement: () => scrollRef.current,
    estimateSize: () => 120,
    overscan: 6,
    enabled: useVirtual,
  });

  useEffect(() => {
    const element = scrollRef.current;
    if (!element || !stickRef.current) return;
    element.scrollTop = element.scrollHeight;
  }, [messages]);

  useEffect(() => {
    if (preserveDistanceRef.current === null) return;
    const element = scrollRef.current;
    if (!element) return;
    element.scrollTop = element.scrollHeight - preserveDistanceRef.current;
    preserveDistanceRef.current = null;
  }, [messages.length]);

  const handleScroll = useCallback(() => {
    const element = scrollRef.current;
    if (!element) return;
    const distance =
      element.scrollHeight - element.scrollTop - element.clientHeight;
    stickRef.current = distance < AUTO_STICK_DISTANCE;
    setShowJump(!stickRef.current);

    if (
      element.scrollTop < LOAD_MORE_THRESHOLD &&
      hasMore &&
      !loadingMore &&
      onLoadMore
    ) {
      preserveDistanceRef.current = element.scrollHeight - element.scrollTop;
      onLoadMore();
    }
  }, [hasMore, loadingMore, onLoadMore]);

  const jumpToBottom = () => {
    const element = scrollRef.current;
    if (!element) return;
    stickRef.current = true;
    setShowJump(false);
    element.scrollTop = element.scrollHeight;
  };

  const renderItem = (message: Message) => {
    const target = retryTargets.get(message.id);
    return (
      <MessageItem
        message={message}
        onRetry={
          onRetry && target ? () => onRetry(target) : undefined
        }
      />
    );
  };

  return (
    <div className="relative flex min-h-0 flex-1 flex-col">
      <div
        ref={scrollRef}
        onScroll={handleScroll}
        className="thin-scrollbar flex-1 overflow-y-auto"
      >
        <div className="mx-auto w-full max-w-3xl px-4 py-6 sm:px-6">
          {loading && messages.length === 0 ? (
            <MessageSkeleton />
          ) : error && messages.length === 0 ? (
            <div className="flex flex-col items-center gap-3 py-16 text-center">
              <p className="text-sm text-muted-foreground">{error}</p>
              {onReload && (
                <Button variant="outline" size="sm" onClick={onReload}>
                  <RotateCcw className="size-3.5" />
                  重新加载
                </Button>
              )}
            </div>
          ) : useVirtual ? (
            <div
              style={{
                height: virtualizer.getTotalSize(),
                position: "relative",
              }}
            >
              {virtualizer.getVirtualItems().map((row) => (
                <div
                  key={messages[row.index].id}
                  ref={virtualizer.measureElement}
                  data-index={row.index}
                  className="absolute top-0 left-0 w-full pb-6"
                  style={{ transform: `translateY(${row.start}px)` }}
                >
                  {renderItem(messages[row.index])}
                </div>
              ))}
            </div>
          ) : (
            <div className="space-y-6">
              {hasMore && (
                <p className="text-center text-xs text-muted-foreground">
                  {loadingMore ? "正在加载更早的消息…" : "上滑加载更早消息"}
                </p>
              )}
              {messages.map((message) => (
                <div key={message.id}>{renderItem(message)}</div>
              ))}
            </div>
          )}
        </div>
      </div>

      {showJump && (
        <Button
          variant="outline"
          size="sm"
          className="absolute bottom-4 left-1/2 -translate-x-1/2 gap-1.5 shadow-md"
          onClick={jumpToBottom}
        >
          <ArrowDown className="size-3.5" />
          回到底部
        </Button>
      )}
    </div>
  );
}
