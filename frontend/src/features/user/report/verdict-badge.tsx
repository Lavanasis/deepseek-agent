import { Badge } from "@/components/ui/badge";
import type { Verdict } from "@/types/user/case";

const VERDICT_MAP: Record<
  Verdict,
  { label: string; variant: "destructive" | "warning" | "success" }
> = {
  fake: { label: "高度疑似伪造", variant: "destructive" },
  inconclusive: { label: "证据不足", variant: "warning" },
  real: { label: "未发现伪造迹象", variant: "success" },
};

export function VerdictBadge({ verdict }: { verdict: Verdict }) {
  const config = VERDICT_MAP[verdict] ?? VERDICT_MAP.inconclusive;
  return <Badge variant={config.variant}>{config.label}</Badge>;
}
