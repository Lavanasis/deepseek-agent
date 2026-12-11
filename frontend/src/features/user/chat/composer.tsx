"use client";

import { useEffect, useRef } from "react";
import { ArrowUp, ImagePlus, Square } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";

interface ComposerProps {
  value: string;
  onValueChange: (value: string) => void;
  onSend: () => void;
  onStop: () => void;
  generating: boolean;
}

export function Composer({
  value,
  onValueChange,
  onSend,
  onStop,
  generating,
}: ComposerProps) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const textarea = textareaRef.current;
    if (!textarea) return;
    textarea.style.height = "auto";
    textarea.style.height = `${Math.min(textarea.scrollHeight, 168)}px`;
  }, [value]);

  const canSend = value.trim().length > 0 && !generating;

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
        <div className="flex items-end gap-2 rounded-xl border border-input bg-card p-1.5 shadow-xs transition-[box-shadow,border-color] focus-within:border-ring focus-within:ring-[3px] focus-within:ring-ring/20">
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            className="mb-0.5 shrink-0 text-muted-foreground opacity-60"
            aria-disabled
            title="检测能力将在下一阶段开放"
            onClick={() =>
              toast.info("检测能力将在下一阶段开放，当前支持纯文字对话")
            }
          >
            <ImagePlus className="size-4" />
            <span className="sr-only">上传图片（暂未开放）</span>
          </Button>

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
          <span>当前支持纯文字对话</span>
          <span aria-hidden>·</span>
          <span>Enter 发送 · Shift + Enter 换行</span>
        </p>
      </div>
    </div>
  );
}
