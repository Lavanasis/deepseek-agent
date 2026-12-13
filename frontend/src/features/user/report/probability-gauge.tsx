interface ProbabilityGaugeProps {
  prob: number;
  threshold: number;
  realThreshold?: number;
}

/**
 * 概率条：只呈现「当前概率 + 两个判定阈值」。
 * 主数字由判定区展示，这里不再重复百分比与 0/1 两端刻度。
 */
export function ProbabilityGauge({
  prob,
  threshold,
  realThreshold = 0.3,
}: ProbabilityGaugeProps) {
  const percent = Math.min(100, Math.max(0, prob * 100));

  return (
    <div className="space-y-2">
      <div
        role="img"
        aria-label={`伪造概率 ${percent.toFixed(1)}%，判定阈值 ${threshold.toFixed(2)}`}
        className="relative h-3 rounded-full bg-gradient-to-r from-emerald-400 via-amber-300 to-rose-400"
      >
        <span
          className="absolute -top-1 -bottom-1 w-px bg-foreground/30"
          style={{ left: `${realThreshold * 100}%` }}
        />
        <span
          className="absolute -top-1 -bottom-1 w-px bg-foreground/30"
          style={{ left: `${threshold * 100}%` }}
        />
        <span
          className="absolute top-1/2 size-4 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white bg-foreground shadow"
          style={{ left: `${percent}%` }}
        />
      </div>
      <div className="flex justify-end gap-3 text-[11px] text-muted-foreground">
        <span>fake ≥ {threshold.toFixed(2)}</span>
        <span>real ≤ {realThreshold.toFixed(2)}</span>
      </div>
    </div>
  );
}
