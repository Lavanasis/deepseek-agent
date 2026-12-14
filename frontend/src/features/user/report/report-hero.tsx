import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Limitations } from "@/features/user/report/limitations";
import { ProbabilityGauge } from "@/features/user/report/probability-gauge";
import { VerdictBadge } from "@/features/user/report/verdict-badge";
import type { CaseReport } from "@/types/user/case";

/** 判定区：首屏只回答「判定是什么、概率多少、依据是什么模型」。 */
export function ReportHero({ report }: { report: CaseReport }) {
  const { decision } = report;

  return (
    <Card>
      <CardHeader>
        <CardTitle>判定结果</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4 p-5 pt-0">
        <VerdictBadge verdict={decision.verdict} />

        <div className="flex flex-wrap items-end gap-x-3 gap-y-1">
          <span className="pb-1 text-xs text-muted-foreground">伪造概率</span>
          <span className="text-[32px] leading-none font-semibold tabular-nums">
            {(decision.prob * 100).toFixed(1)}%
          </span>
        </div>

        <ProbabilityGauge
          prob={decision.prob}
          threshold={decision.threshold}
        />

        {report.insight && (
          <div className="space-y-1 text-xs leading-relaxed text-muted-foreground">
            <p>{report.insight.marginText}</p>
            {report.insight.marginDirection !== "inside" && (
              <p>距离判定线越远，结论通常越稳定。</p>
            )}
          </div>
        )}

        <p className="line-clamp-2 text-xs leading-relaxed text-muted-foreground">
          {report.confidenceNote}
        </p>

        <Limitations items={report.limitations} />
      </CardContent>
    </Card>
  );
}
