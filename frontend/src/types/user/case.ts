/** Case、报告、判定与 SSE 事件类型：与后端 `schemas/case.py` 对齐。 */

export type CaseStatus = "registered" | "analyzing" | "ready" | "failed";
export type Verdict = "fake" | "real" | "inconclusive";
export type DecisionMode = "single" | "fusion";

export interface CasePreprocess {
  faceCropBox?: number[];
  scale?: number;
  outputSize?: number[];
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
  verdict: Verdict;
  agreement?: number | null;
  algorithmIds: string[];
}

export interface TimelineSegment {
  start: number;
  end: number;
  score: number;
  verdict: Verdict;
}

export interface CaseReport {
  caseId: string;
  mediaId: string;
  status: "ready" | "failed";
  algorithms: AlgorithmResult[];
  decision: Decision;
  timeline: TimelineSegment[];
  evidenceIds: string[];
  confidenceNote: string;
  limitations: string[];
  generatedAt: string;
}

export interface CaseDetail {
  case: DetectionCase;
  report: CaseReport | null;
  evidenceIds: string[];
}

/** `message` 事件按 type 区分进度与新增证据。 */
export interface CaseProgressEvent {
  type: "progress";
  stage: string;
  percent?: number;
  message?: string;
}

export interface CaseEvidenceAddedEvent {
  type: "evidence_added";
  evidenceId: string;
  evidenceType: string;
}

export interface CaseTokenEvent {
  type: "token";
  text: string;
}

export type CaseMessagePayload =
  | CaseProgressEvent
  | CaseEvidenceAddedEvent
  | CaseTokenEvent;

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
  onMessage: (payload: CaseMessagePayload) => void;
  onDone: (payload: CaseDoneEvent) => void;
  onError: (payload: CaseErrorPayload) => void;
}
