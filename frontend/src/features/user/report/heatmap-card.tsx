"use client";

/* eslint-disable @next/next/no-img-element -- 报告图片由后端二进制接口提供，需按原始尺寸展示 */

import { useState } from "react";
import { Flame } from "lucide-react";

import { caseHeatmapUrl } from "@/api/user/cases";
import { ImageZoom } from "@/features/user/report/image-zoom";

/** 热力图卡片：展示算法 1 的 Grad-CAM 叠加图。 */
export function HeatmapCard({ caseId }: { caseId: string }) {
  const [failed, setFailed] = useState(false);

  if (failed) {
    return (
      <figure className="flex flex-col overflow-hidden rounded-xl border border-border/80 bg-card shadow-sm">
        <div className="flex h-[280px] flex-col items-center justify-center gap-2 bg-muted/40 px-4 text-center sm:h-[320px]">
          <Flame className="size-6 text-muted-foreground" />
          <p className="text-xs text-muted-foreground">
            本次算法未输出热力图
          </p>
        </div>
        <figcaption className="border-t border-border/70 px-3 py-2 text-[11px] text-muted-foreground">
          低 ← 关注区域（不代表因果）→ 高
        </figcaption>
      </figure>
    );
  }

  const src = caseHeatmapUrl(caseId);

  return (
    <figure className="flex flex-col overflow-hidden rounded-xl border border-border/80 bg-card shadow-sm">
      <div className="flex h-[280px] items-center justify-center bg-muted/40 sm:h-[320px]">
        <ImageZoom src={src} alt="人脸伪造 Grad-CAM 热力图">
          <img
            src={src}
            alt="人脸伪造 Grad-CAM 热力图"
            loading="lazy"
            className="h-full w-full object-contain"
            onError={() => setFailed(true)}
          />
        </ImageZoom>
      </div>
      <figcaption className="border-t border-border/70 px-3 py-2 text-[11px] text-muted-foreground">
        热力图 · 红色为高响应区域（不代表因果）
      </figcaption>
    </figure>
  );
}
