"use client";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { AlgorithmTable } from "@/features/user/report/algorithm-table";
import { FileInfo } from "@/features/user/report/file-info";
import { MainEvidence } from "@/features/user/report/main-evidence";
import { ReportFooter } from "@/features/user/report/report-footer";
import { ReportHero } from "@/features/user/report/report-hero";
import type { CaseReport, DetectionCase } from "@/types/user/case";

interface ReportViewProps {
  caseItem: DetectionCase;
  report: CaseReport;
}

/** 报告页组合层：判定结果 → 检测明细 → 检测影像 → 报告信息。 */
export function ReportView({ caseItem, report }: ReportViewProps) {
  return (
    <div className="space-y-5">
      <ReportFooter fingerprint={report.fingerprint} />

      <ReportHero report={report} />

      <Card>
        <CardHeader>
          <CardTitle>检测明细</CardTitle>
          <CardDescription>
            算法版本、分数与文件信息全部落库，不重复展示同一事实。
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <AlgorithmTable algorithms={report.algorithms} />
          <div className="border-t border-border/70 pt-3">
            <FileInfo fingerprint={report.fingerprint} />
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>检测影像</CardTitle>
          <CardDescription>
            原图、算法裁剪的人脸与 Grad-CAM 热力图。
          </CardDescription>
        </CardHeader>
        <CardContent>
          <MainEvidence caseItem={caseItem} report={report} />
        </CardContent>
      </Card>
    </div>
  );
}
