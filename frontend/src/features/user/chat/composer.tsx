"use client";

import { useEffect, useRef } from "react";
import Image from "next/image";
import { ArrowUp, ImagePlus, Square, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";

interface ComposerProps {
  value: string;
  onValueChange: (value: string) => void;
  onSend: () => void;
  onStop: () => void;
  generating: boolean;
  cooldownSeconds: number;
  onPickMedia?: (file: File) => void;
  mediaDisabledReason?: string;
  pendingMedia?: { url: string; name: string } | null;
  onRemoveMedia?: () => void;
}

export function Composer({
  value,
  onValueChange,
  onSend,
  onStop,
  generating,
  cooldownSeconds,
  onPickMedia,
  mediaDisabledReason,
  pendingMedia = null,
  onRemoveMedia,
}: ComposerProps) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const textarea = textareaRef.current;
    if (!textarea) return;
    textarea.style.height = "auto";
    textarea.style.height = `${Math.min(textarea.scrollHeight, 168)}px`;
  }, [value]);

  const canSend =
    (value.trim().length > 0 || Boolean(pendingMedia)) &&
    !generating &&
    cooldownSeconds === 0;

  const handleKeyDown = (event: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.nativeEvent.isComposing) return;
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      if (canSend) onSend();
    }
  };

  return (
    <div className="border-t border-border/70 bg-card/80 px-3 pt-3 pb-3 backdrop-blur sm:px-4 sm:pb-4">
      <div className="mx-auto w-full max-w-3xl">
        {pendingMedia && (
          <div className="mb-2 flex items-center gap-2 rounded-lg border border-border/80 bg-card p-2">
            <Image
              src={pendingMedia.url}
              alt={pendingMedia.name}
              width={40}
              height={40}
              unoptimized
              className="size-10 rounded object-cover"
            />
            <span className="min-w-0 flex-1 truncate text-xs text-muted-foreground">
              {pendingMedia.name}
            </span>
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              className="size-6 text-muted-foreground"
              aria-label="移除图片"
              onClick={onRemoveMedia}
            >
              <X className="size-3.5" />
            </Button>
          </div>
        )}

        <div className="flex items-end gap-2 rounded-xl border border-input bg-card p-1.5 shadow-xs transition-[box-shadow,border-color] focus-within:border-ring focus-within:ring-[3px] focus-within:ring-ring/20">
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            className="mb-0.5 shrink-0 text-muted-foreground"
            disabled={
              !onPickMedia || Boolean(mediaDisabledReason)
            }
            title={mediaDisabledReason ?? "上传图片进行检测"}
            aria-label={mediaDisabledReason ?? "上传图片进行检测"}
            onClick={() => fileInputRef.current?.click()}
          >
            <ImagePlus className="size-4" />
          </Button>
          <input
            ref={fileInputRef}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            className="hidden"
            onChange={(event) => {
              const file = event.target.files?.[0];
              event.target.value = "";
              if (file) onPickMedia?.(file);
            }}
          />

          <Textarea
            ref={textareaRef}
            value={value}
            onChange={(event) => onValueChange(event.target.value)}
            onKeyDown={handleKeyDown}
            rows={1}
            placeholder="输入你的问题，Enter 发送…"
            className="max-h-[168px] min-h-9 flex-1 resize-none border-0 bg-transparent px-1 py-2 shadow-none focus-visible:ring-0"
          />

          {generating ? (
            <Button
              type="button"
              variant="outline"
              size="icon-sm"
              className="mb-0.5 shrink-0"
              onClick={onStop}
              aria-label="停止生成"
            >
              <Square className="size-3.5 fill-current" />
            </Button>
          ) : (
            <Button
              type="button"
              size="icon-sm"
              className={cn("mb-0.5 shrink-0", !canSend && "opacity-60")}
              onClick={onSend}
              disabled={!canSend}
              aria-label="发送消息"
            >
              <ArrowUp className="size-4" />
            </Button>
          )}
        </div>

        <p className="mt-2 flex flex-wrap items-center justify-center gap-x-2 gap-y-0.5 text-center text-[11px] text-muted-foreground">
          {cooldownSeconds > 0 ? (
            <span className="text-amber-600">
              请求过于频繁，请 {cooldownSeconds} 秒后再试
            </span>
          ) : (
            <>
              <span>支持文字对话与图片检测</span>
              <span aria-hidden>·</span>
              <span>Enter 发送 · Shift + Enter 换行</span>
            </>
          )}
        </p>
      </div>
    </div>
  );
}
