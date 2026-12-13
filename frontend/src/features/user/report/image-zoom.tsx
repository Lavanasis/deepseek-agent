"use client";

/* eslint-disable @next/next/no-img-element -- 报告图片由后端二进制接口提供，需按原始尺寸展示 */

import { useState, type ReactNode } from "react";

import {
  Dialog,
  DialogContent,
  DialogTitle,
} from "@/components/ui/dialog";
import { cn } from "@/lib/utils";

interface ImageZoomProps {
  src: string;
  alt: string;
  className?: string;
  /** 缩略图内容，可自带人脸框等覆盖层。 */
  children?: ReactNode;
  /** 放大后的内容，缺省为原图。 */
  zoomContent?: ReactNode;
}

/** 图片点击放大：复用全局 Dialog，Esc 关闭。 */
export function ImageZoom({
  src,
  alt,
  className,
  children,
  zoomContent,
}: ImageZoomProps) {
  const [open, setOpen] = useState(false);

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label={`放大查看${alt}`}
        className={cn(
          "relative block h-full w-full cursor-zoom-in overflow-hidden",
          className
        )}
      >
        {children ?? (
          <img
            src={src}
            alt={alt}
            loading="lazy"
            className="h-full w-full object-contain"
          />
        )}
      </button>

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-3xl p-2">
          <DialogTitle className="sr-only">{alt}</DialogTitle>
          <div className="flex max-h-[80vh] items-center justify-center overflow-hidden rounded-lg bg-muted/40">
            {zoomContent ?? (
              <img
                src={src}
                alt={alt}
                className="max-h-[78vh] w-full object-contain"
              />
            )}
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
}
