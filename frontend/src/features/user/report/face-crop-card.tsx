"use client";

/* eslint-disable @next/next/no-img-element -- 报告图片由后端二进制接口提供，需按原始尺寸展示 */

import { useState } from "react";

import { caseFaceCropUrl } from "@/api/user/cases";
import { mediaContentUrl } from "@/api/user/media";
import { ImageZoom } from "@/features/user/report/image-zoom";
import { VerdictBadge } from "@/features/user/report/verdict-badge";
import type { Verdict } from "@/types/user/case";

interface FaceCropCardProps {
  caseId: string;
  mediaId: string;
  verdict: Verdict;
  prob: number;
}

/** 人脸区域卡片：展示算法 1 实际裁剪并送入模型的人脸图。 */
export function FaceCropCard({
  caseId,
  mediaId,
  verdict,
  prob,
}: FaceCropCardProps) {
  const [fallback, setFallback] = useState(false);
  const src = fallback ? mediaContentUrl(mediaId) : caseFaceCropUrl(caseId);
  const alt = fallback
    ? "未获取到人脸裁剪图，展示原图"
    : "算法裁剪的人脸区域";

  return (
    <figure className="flex flex-col overflow-hidden rounded-xl border border-border/80 bg-card shadow-sm">
      <div className="flex h-[280px] items-center justify-center bg-muted/40 sm:h-[320px]">
        <ImageZoom src={src} alt={alt}>
          <img
            src={src}
            alt={alt}
            loading="lazy"
            className="h-full w-full object-contain"
            onError={() => setFallback(true)}
          />
        </ImageZoom>
      </div>
      <figcaption className="flex items-center justify-between gap-2 border-t border-border/70 px-3 py-2">
        <VerdictBadge verdict={verdict} />
        <span className="text-xs tabular-nums text-muted-foreground">
          {(prob * 100).toFixed(1)}%
        </span>
      </figcaption>
      {fallback && (
        <p className="border-t border-border/70 px-3 py-1.5 text-[11px] text-muted-foreground">
          未获取到人脸裁剪图，展示原图
        </p>
      )}
    </figure>
  );
}
