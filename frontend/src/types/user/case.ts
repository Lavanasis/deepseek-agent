/** Case、报告、判定与 SSE 事件类型：与后端 `schemas/case.py` 对齐。 */

export type CaseStatus = "analyzing" | "ready" | "failed";
export type Verdict = "fake" | "real" | "inconclusive";
export type DecisionMode = "single" | "fusion";

export interface CasePreprocess {
  /** 算法 1 实际裁剪框 [left, top, right, bottom]，与后端 preprocess 字段同名。 */
  box?: number[];
  scale?: number;
  output_size?: number[];
  face_crop_uri?: string;
  heatmap_uri?: string;
}

export interface DetectionCase {
  id: string;
  conversationId: string;
  mediaId: string;
  status: CaseStatus;
  focusWindow?: number[] | null;
  mentionedEvidence: string[];
  preprocess: CasePreprocess;
  errorCode?: string | null;
  errorMessage?: string | null;
  createdAt: string;
  updatedAt: string;
  readyAt?: string | null;
}

export interface AlgorithmResult {
  id: string;
  name: string;
  version: string;
  fakeProbability: number;
  threshold: number;
  latencyMs: number;
}

export interface Decision {
  mode: DecisionMode;
  prob: number;
  threshold: number;
  /** 真实判定线；旧报告缺失时按 0.30 处理 */
  realThreshold?: number;
  verdict: Verdict;
  agreement?: number | null;
  algorithmIds: string[];
}

export type MarginDirection = "above" | "below" | "inside";
export type HeatFocusLevel = "scattered" | "focused" | "widespread";

export interface ReportInsight {
  summary: string;
  marginText: string;
  marginDirection: MarginDirection;
}

export interface FingerprintAlgorithm {
  id: string;
  name: string;
  version: string;
  latencyMs: number;
}

export interface ReportFingerprint {
  caseId: string;
  sha256: string;
  fileSizeBytes: number;
  width?: number | null;
  height?: number | null;
  faceAreaRatio?: number | null;
  software?: string | null;
  make?: string | null;
  model?: string | null;
  fileFormat?: string | null;
  algorithms: FingerprintAlgorithm[];
  generatedAt: string;
}

export interface TimelineSegment {
  start: number;
  end: number;
  score: number;
  verdict: Verdict;
}

export interface CaseReport {
  caseId: string;
  status: "ready" | "failed";
  algorithms: AlgorithmResult[];
  decision: Decision;
  timeline: TimelineSegment[];
  confidenceNote: string;
  limitations: string[];
  generatedAt: string;
  /** 以下为新增可选字段，旧报告缺失时按隐藏处理 */
  insight?: ReportInsight | null;
  heatFocusLevel?: HeatFocusLevel | null;
  consistency?: { headsAgree: boolean } | null;
  stability?: { stable: boolean } | null;
  suggestedQuestions?: string[];
  fingerprint?: ReportFingerprint | null;
}

export interface CaseDetail {
  case: DetectionCase;
  report: CaseReport | null;
}

/** `message` 事件：当前只有分析进度。 */
export interface CaseProgressEvent {
  type: "progress";
  stage: string;
  percent?: number;
  message?: string;
}

export interface CaseDoneEvent {
  caseId: string;
  status: CaseStatus;
  verdict?: Verdict;
}

export interface CaseErrorPayload {
  error: {
    code: string;
    message: string;
  };
}

export interface CaseEventHandlers {
  signal: AbortSignal;
  afterSeq?: number;
  onMessage: (payload: CaseProgressEvent) => void;
  onDone: (payload: CaseDoneEvent) => void;
  onError: (payload: CaseErrorPayload) => void;
}
