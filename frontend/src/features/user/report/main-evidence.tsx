"use client";

import { FaceCropCard } from "@/features/user/report/face-crop-card";
import { HeatmapCard } from "@/features/user/report/heatmap-card";
import { OriginalImageCard } from "@/features/user/report/original-image-card";
import type { CaseReport, DetectionCase } from "@/types/user/case";

interface MainEvidenceProps {
  caseItem: DetectionCase;
  report: CaseReport;
}

/** 主证据：原图 → 算法裁剪人脸 → 热力图，≥1024px 三列等宽。 */
export function MainEvidence({ caseItem, report }: MainEvidenceProps) {
  return (
    <section
      aria-label="主证据"
      className="grid gap-3 lg:grid-cols-3"
    >
      <OriginalImageCard mediaId={caseItem.mediaId} />
      <FaceCropCard
        caseId={caseItem.id}
        mediaId={caseItem.mediaId}
        verdict={report.decision.verdict}
        prob={report.decision.prob}
      />
      <HeatmapCard caseId={caseItem.id} />
    </section>
  );
}
