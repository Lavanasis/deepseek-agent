"use client";

import { useRef, useState } from "react";
import { ImagePlus, Upload, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { MediaPreview } from "@/features/user/media/components/media-preview";
import { cn } from "@/lib/utils";

const ALLOWED_TYPES = ["image/jpeg", "image/png", "image/webp"];
const MAX_BYTES = 10 * 1024 * 1024;

interface MediaUploaderProps {
  file: File | null;
  disabled?: boolean;
  onSelect: (file: File | null) => void;
}

export function MediaUploader({
  file,
  disabled,
  onSelect,
}: MediaUploaderProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const accept = (candidate: File | undefined) => {
    if (!candidate) return;
    if (!ALLOWED_TYPES.includes(candidate.type)) {
      setError("仅支持 jpg / png / webp 图片");
      return;
    }
    if (candidate.size > MAX_BYTES) {
      setError("图片不能超过 10 MB");
      return;
    }
    setError(null);
    onSelect(candidate);
  };

  if (file) {
    return (
      <div className="space-y-3">
        <MediaPreview file={file} />
        <div className="flex items-center justify-between gap-3">
          <div className="min-w-0">
            <p className="truncate text-sm font-medium">{file.name}</p>
            <p className="text-xs text-muted-foreground">
              {(file.size / 1024 / 1024).toFixed(2)} MB
            </p>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={disabled}
            onClick={() => onSelect(null)}
          >
            <X className="size-3.5" />
            重新选择
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <button
        type="button"
        disabled={disabled}
        onClick={() => inputRef.current?.click()}
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          accept(event.dataTransfer.files?.[0]);
        }}
        className={cn(
          "flex w-full flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-border bg-card px-6 py-12 text-center transition-colors",
          dragging && "border-primary bg-primary/5",
          disabled && "opacity-60"
        )}
      >
        <span className="flex size-12 items-center justify-center rounded-full bg-primary/10 text-primary">
          <ImagePlus className="size-5" />
        </span>
        <span className="space-y-1">
          <span className="block text-sm font-medium">
            点击或拖拽图片到此处
          </span>
          <span className="block text-xs text-muted-foreground">
            支持 jpg / png / webp，最大 10 MB；会由算法统一检测并裁剪人脸
          </span>
        </span>
      </button>
      <input
        ref={inputRef}
        type="file"
        accept={ALLOWED_TYPES.join(",")}
        className="hidden"
        onChange={(event) => {
          accept(event.target.files?.[0]);
          event.target.value = "";
        }}
      />
      {error && (
        <p className="flex items-center gap-1.5 text-xs text-destructive">
          <Upload className="size-3.5" />
          {error}
        </p>
      )}
    </div>
  );
}
