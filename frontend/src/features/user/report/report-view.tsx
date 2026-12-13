"use client";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { AlgorithmTable } from "@/features/user/report/algorithm-table";
import { MainEvidence } from "@/features/user/report/main-evidence";
import { ReportHero } from "@/features/user/report/report-hero";
import { EvidencePanel } from "@/features/user/evidence/evidence-panel";
import type { CaseReport, DetectionCase } from "@/types/user/case";
import type { Evidence } from "@/types/user/evidence";

interface ReportViewProps {
  caseItem: DetectionCase;
  report: CaseReport;
  evidences: Evidence[];
}

/** 报告页组合层：判定区 → 主证据 → 明细，数据全部由 CaseView 注入。 */
export function ReportView({ caseItem, report, evidences }: ReportViewProps) {
  return (
    <div className="space-y-5">
      <ReportHero report={report} />

      <MainEvidence caseItem={caseItem} report={report} />

      <Card>
        <CardHeader>
          <CardTitle>检测明细</CardTitle>
          <CardDescription>
            算法版本与阈值全部落库；证据只来自算法可测事实。
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <AlgorithmTable algorithms={report.algorithms} />
          <div className="border-t border-border/70 pt-3">
            <EvidencePanel evidences={evidences} />
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
