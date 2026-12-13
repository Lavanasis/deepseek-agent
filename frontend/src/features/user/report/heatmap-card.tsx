import { Flame } from "lucide-react";

/** 热力图卡片：当前算法链路尚未输出热力图，固定占位并说明原因。 */
export function HeatmapCard() {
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
