import type { ReportFingerprint } from "@/types/user/case";

function formatBytes(bytes: number): string {
  if (bytes >= 1024 * 1024) {
    return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  }
  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

function formatRatio(ratio?: number | null): string | null {
  if (ratio === null || ratio === undefined) return null;
  return `约 ${Math.round(ratio * 100)}%`;
}

/** 文件信息：嵌入检测明细，不单独成卡。 */
export function FileInfo({
  fingerprint,
}: {
  fingerprint?: ReportFingerprint | null;
}) {
  if (!fingerprint) return null;

  const rows: { label: string; value: string }[] = [];
  if (fingerprint.width && fingerprint.height) {
    rows.push({
      label: "分辨率",
      value: `${fingerprint.width} × ${fingerprint.height}`,
    });
  }
  rows.push({ label: "大小", value: formatBytes(fingerprint.fileSizeBytes) });
  if (fingerprint.fileFormat) {
    rows.push({ label: "格式", value: fingerprint.fileFormat });
  }
  const ratio = formatRatio(fingerprint.faceAreaRatio);
  if (ratio) {
    rows.push({ label: "人脸框占比", value: ratio });
  }
  const device = [fingerprint.make, fingerprint.model]
    .filter(Boolean)
    .join(" ");
  if (device) {
    rows.push({ label: "拍摄设备", value: device });
  }
  rows.push({
    label: "编辑痕迹",
    value: fingerprint.software
      ? `${fingerprint.software}（仅供参考，不参与判定）`
      : "元数据中未记录编辑软件",
  });

  return (
    <div className="space-y-2">
      <h3 className="text-xs font-medium text-muted-foreground">文件信息</h3>
      <dl className="grid gap-1.5 text-xs sm:grid-cols-2">
        {rows.map((row) => (
          <div key={row.label} className="flex gap-2">
            <dt className="w-20 shrink-0 text-muted-foreground">
              {row.label}
            </dt>
            <dd className="min-w-0 break-words">{row.value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
