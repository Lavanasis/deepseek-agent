"use client";

import { useMemo } from "react";
import { FileSearch } from "lucide-react";

import { EmptyState } from "@/components/shared/empty-state";
import type { Evidence } from "@/types/user/evidence";

const LABELS = {
  global_prob: "全局概率",
  metadata: "媒体元数据",
  model_limitation: "模型局限",
} as const;

interface SummaryLine {
  key: string;
  label: string;
  value: string;
}

function formatProbability(evidence: Evidence): string {
  return typeof evidence.value === "number"
    ? evidence.value.toFixed(4)
    : String(evidence.value ?? "—");
}

function buildSummary(evidences: Evidence[]): SummaryLine[] {
  const global = evidences.find((item) => item.type === "global_prob");
  const metadata = evidences.filter((item) => item.type === "metadata");
  const limitation = evidences.find((item) => item.type === "model_limitation");
  const lines: SummaryLine[] = [];

  if (global) {
    const threshold =
      global.threshold !== null && global.threshold !== undefined
        ? `（阈值 ${global.threshold.toFixed(2)}）`
        : "";
    lines.push({
      key: "global_prob",
      label: LABELS.global_prob,
      value: `${formatProbability(global)}${threshold}`,
    });
  }

  const resolution = metadata.find((item) => item.metric === "resolution");
  const mime = metadata.find((item) => item.metric === "mime");
  const metadataParts: string[] = [];
  if (resolution?.value !== null && resolution?.value !== undefined) {
    metadataParts.push(String(resolution.value).replace(/x/i, "×"));
  }
  if (mime?.value !== null && mime?.value !== undefined) {
    metadataParts.push(String(mime.value));
  }
  if (metadataParts.length === 0 && metadata.length > 0) {
    metadataParts.push(metadata.map((item) => item.text).join(" · "));
  }
  if (metadataParts.length > 0) {
    lines.push({
      key: "metadata",
      label: LABELS.metadata,
      value: metadataParts.join(" · "),
    });
  }

  if (limitation) {
    lines.push({
      key: "model_limitation",
      label: LABELS.model_limitation,
      value: limitation.text,
    });
  }

  return lines;
}

/** 检测明细：只展示结论摘要，不提供展开与键值详情。 */
export function EvidencePanel({ evidences }: { evidences: Evidence[] }) {
  const lines = useMemo(() => buildSummary(evidences), [evidences]);

  if (lines.length === 0) {
    return (
      <EmptyState
        icon={FileSearch}
        title="本次检测未生成证据"
        description="算法没有输出可引用的指标，报告结论与算法表仍然有效。"
        className="py-8"
      />
    );
  }

  return (
    <ul className="space-y-1.5 text-xs leading-relaxed">
      {lines.map((line) => (
        <li key={line.key} className="flex gap-1.5">
          <span className="shrink-0 text-muted-foreground">{line.label}</span>
          <span className="min-w-0 break-all">{line.value}</span>
        </li>
      ))}
    </ul>
  );
}
