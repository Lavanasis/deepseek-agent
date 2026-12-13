/** 证据类型：与后端 `EvidenceOut` 对齐。 */

export type EvidenceType =
  | "global_prob"
  | "heatmap_metric"
  | "metadata"
  | "model_limitation"
  | "frame_score"
  | "segment_score";

export type EvidenceValueType = "number" | "string" | "boolean";

export interface Evidence {
  id: string;
  caseId: string;
  mediaId: string;
  source: string;
  type: EvidenceType;
  metric: string;
  value: number | string | boolean | null;
  valueType: EvidenceValueType;
  unit?: string | null;
  threshold?: number | null;
  region?: string | null;
  window?: [number, number] | null;
  frameTsMs?: number | null;
  text: string;
  createdAt: string;
}
