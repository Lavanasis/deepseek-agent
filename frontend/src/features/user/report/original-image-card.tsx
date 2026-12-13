/* eslint-disable @next/next/no-img-element -- 报告图片由后端二进制接口提供，需按原始尺寸展示 */

import { mediaContentUrl } from "@/api/user/media";
import { ImageZoom } from "@/features/user/report/image-zoom";

/** 原图卡片：只展示用户上传的原图，不做任何标注。 */
export function OriginalImageCard({ mediaId }: { mediaId: string }) {
  const src = mediaContentUrl(mediaId);

  return (
    <figure className="flex flex-col overflow-hidden rounded-xl border border-border/80 bg-card shadow-sm">
      <div className="flex h-[280px] items-center justify-center bg-muted/40 sm:h-[320px]">
        <ImageZoom src={src} alt="检测原图">
          <img
            src={src}
            alt="检测原图"
            loading="lazy"
            className="h-full w-full object-contain"
          />
        </ImageZoom>
      </div>
      <figcaption className="border-t border-border/70 px-3 py-2 text-xs text-muted-foreground">
        原图
      </figcaption>
    </figure>
  );
}
