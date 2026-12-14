"use client";

import { useState } from "react";
import { Check, Copy } from "lucide-react";

import type { ReportFingerprint } from "@/types/user/case";

function shortHash(value: string): string {
  if (value.length <= 16) return value;
  return `${value.slice(0, 8)}…${value.slice(-5)}`;
}

function formatSeconds(latencyMs: number): string {
  if (!Number.isFinite(latencyMs) || latencyMs <= 0) return "—";
  return `${(latencyMs / 1000).toFixed(1)} 秒`;
}

/** 报告信息：默认收起，指纹可复制，不暴露内部存储路径。 */
export function ReportFooter({
  fingerprint,
}: {
  fingerprint?: ReportFingerprint | null;
}) {
  const [copied, setCopied] = useState(false);
  if (!fingerprint) return null;

  const latency = Math.max(
    ...fingerprint.algorithms.map((item) => item.latencyMs)
  );
  const generated = new Date(fingerprint.generatedAt);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(fingerprint.sha256);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      // 剪贴板不可用时保持原样，不打断阅读
    }
  };

  return (
    <details className="rounded-xl border border-border/80 bg-card px-4 py-3 text-xs">
      <summary className="cursor-pointer list-none font-medium text-muted-foreground">
        报告信息
      </summary>
      <dl className="mt-3 grid gap-1.5 sm:grid-cols-2">
        <div className="flex gap-2">
          <dt className="w-16 shrink-0 text-muted-foreground">报告编号</dt>
          <dd className="min-w-0 break-all font-mono">
            {fingerprint.caseId}
          </dd>
        </div>
        <div className="flex gap-2">
          <dt className="w-16 shrink-0 text-muted-foreground">算法版本</dt>
          <dd className="min-w-0 break-words">
            {fingerprint.algorithms
              .map((item) => `${item.name} ${item.version}`)
              .join("、")}
          </dd>
        </div>
        <div className="flex gap-2">
          <dt className="w-16 shrink-0 text-muted-foreground">分析耗时</dt>
          <dd>{formatSeconds(latency)}</dd>
        </div>
        <div className="flex gap-2">
          <dt className="w-16 shrink-0 text-muted-foreground">生成时间</dt>
          <dd>{generated.toLocaleString()}</dd>
        </div>
        <div className="flex gap-2 sm:col-span-2">
          <dt className="w-16 shrink-0 text-muted-foreground">文件指纹</dt>
          <dd className="flex min-w-0 items-center gap-1.5 font-mono">
            <span className="truncate">{shortHash(fingerprint.sha256)}</span>
            <button
              type="button"
              onClick={() => void copy()}
              className="inline-flex shrink-0 items-center gap-1 text-muted-foreground transition-colors hover:text-foreground"
            >
              {copied ? (
                <Check className="size-3" />
              ) : (
                <Copy className="size-3" />
              )}
              {copied ? "已复制" : "复制"}
            </button>
          </dd>
        </div>
      </dl>
    </details>
  );
}
