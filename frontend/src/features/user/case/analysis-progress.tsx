import { CheckCircle2, Loader2 } from "lucide-react";

import { Progress } from "@/components/ui/progress";
import type { CaseProgressEvent } from "@/types/user/case";
import { cn } from "@/lib/utils";

const STAGES = [
  { key: "preprocess", label: "预处理 · 人脸裁剪" },
  { key: "infer", label: "运行算法 1" },
  { key: "evidence", label: "生成结构化证据" },
  { key: "report", label: "组装报告" },
];

export function AnalysisProgress({
  events,
}: {
  events: CaseProgressEvent[];
}) {
  const latestPercent = [...events]
    .reverse()
    .find((event) => typeof event.percent === "number")?.percent;
  const currentStage = events[events.length - 1]?.stage;
  const currentIndex = STAGES.findIndex((stage) => stage.key === currentStage);

  return (
    <div className="rounded-xl border border-border/80 bg-card p-5 shadow-sm">
      <div className="flex items-center justify-between">
        <p className="flex items-center gap-2 text-sm font-medium">
          <Loader2 className="size-4 animate-spin text-primary" />
          正在进行单算法分析
        </p>
        <span className="text-xs tabular-nums text-muted-foreground">
          {latestPercent ?? 0}%
        </span>
      </div>
      <Progress className="mt-3" value={latestPercent ?? 5} />
      <ul className="mt-5 space-y-2.5">
        {STAGES.map((stage, index) => {
          const done = currentIndex > index;
          const active = currentIndex === index;
          return (
            <li
              key={stage.key}
              className={cn(
                "flex items-center gap-2 text-sm",
                done && "text-muted-foreground",
                active && "font-medium text-foreground",
                !done && !active && "text-muted-foreground/60"
              )}
            >
              {done ? (
                <CheckCircle2 className="size-4 text-emerald-500" />
              ) : active ? (
                <Loader2 className="size-4 animate-spin text-primary" />
              ) : (
                <span className="size-4 rounded-full border border-border" />
              )}
              {stage.label}
            </li>
          );
        })}
      </ul>
      <p className="mt-4 text-xs leading-relaxed text-muted-foreground">
        图片分析通常很快；若长时间未完成，可刷新页面或稍后重试。
      </p>
    </div>
  );
}
