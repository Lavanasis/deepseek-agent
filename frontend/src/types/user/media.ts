/** 媒体元数据：与后端 `MediaOut` 对齐。 */

export type MediaKind = "image" | "video";
export type MediaSource = "upload" | "url";
export type MediaStatus = "ready" | "failed";

export interface MediaAsset {
  id: string;
  sha256: string;
  kind: MediaKind;
  source: MediaSource;
  mime: string;
  sizeBytes: number;
  width?: number | null;
  height?: number | null;
  durationMs?: number | null;
  fps?: number | null;
  probe: Record<string, string>;
  status: MediaStatus;
  errorCode?: string | null;
  errorMessage?: string | null;
  createdAt: string;
}
