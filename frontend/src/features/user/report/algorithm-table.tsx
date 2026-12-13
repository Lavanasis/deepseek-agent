import type { AlgorithmResult } from "@/types/user/case";

function formatLatency(latencyMs: number): string {
  if (!Number.isFinite(latencyMs) || latencyMs < 1) return "<1 ms";
  return `${Math.round(latencyMs)} ms`;
}

/** 单算法时省略「判定」列；多算法融合时按各自阈值标注。 */
function algorithmVerdict(
  algorithm: AlgorithmResult
): "伪造" | "未达阈值" {
  return algorithm.fakeProbability >= algorithm.threshold ? "伪造" : "未达阈值";
}

export function AlgorithmTable({
  algorithms,
}: {
  algorithms: AlgorithmResult[];
}) {
  if (algorithms.length === 0) return null;

  const sorted = [...algorithms].sort(
    (left, right) => right.fakeProbability - left.fakeProbability
  );
  const multi = sorted.length > 1;

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-border/70 text-left text-xs text-muted-foreground">
            <th className="pb-2 font-medium">算法</th>
            <th className="pb-2 font-medium">版本</th>
            <th className="pb-2 text-right font-medium">分数</th>
            {multi && (
              <th className="pb-2 text-right font-medium">判定</th>
            )}
            <th className="pb-2 text-right font-medium">耗时</th>
          </tr>
        </thead>
        <tbody>
          {sorted.map((algorithm) => (
            <tr key={algorithm.id} className="border-b border-border/40">
              <td className="max-w-[160px] truncate py-2.5 font-medium">
                {algorithm.name}
              </td>
              <td className="py-2.5 text-muted-foreground">
                {algorithm.version}
              </td>
              <td className="py-2.5 text-right tabular-nums">
                {algorithm.fakeProbability.toFixed(4)}
              </td>
              {multi && (
                <td className="py-2.5 text-right text-xs">
                  {algorithmVerdict(algorithm)}
                </td>
              )}
              <td className="py-2.5 text-right tabular-nums text-muted-foreground">
                {formatLatency(algorithm.latencyMs)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
