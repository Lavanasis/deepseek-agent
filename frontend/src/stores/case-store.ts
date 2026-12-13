import { create } from "zustand";

import type {
  CaseDetail,
  CaseErrorPayload,
  CaseProgressEvent,
} from "@/types/user/case";
import type { Evidence } from "@/types/user/evidence";
interface CaseState {
  cases: Map<string, CaseDetail>;
  evidences: Map<string, Evidence>;
  progress: Map<string, CaseProgressEvent[]>;
  errors: Map<string, CaseErrorPayload["error"]>;

  upsertDetail: (detail: CaseDetail) => void;
  upsertEvidence: (evidence: Evidence) => void;
  appendProgress: (caseId: string, event: CaseProgressEvent) => void;
  setError: (caseId: string, error: CaseErrorPayload["error"] | null) => void;
  resetCase: (caseId: string) => void;
  clear: () => void;
}

function withMapEntry<T>(
  source: Map<string, T>,
  key: string,
  value: T
): Map<string, T> {
  const next = new Map(source);
  next.set(key, value);
  return next;
}

export const useCaseStore = create<CaseState>((set) => ({
  cases: new Map(),
  evidences: new Map(),
  progress: new Map(),
  errors: new Map(),

  upsertDetail: (detail) =>
    set((state) => ({
      cases: withMapEntry(state.cases, detail.case.id, detail),
    })),

  upsertEvidence: (evidence) =>
    set((state) => ({
      evidences: withMapEntry(state.evidences, evidence.id, evidence),
    })),

  appendProgress: (caseId, event) =>
    set((state) => {
      const current = state.progress.get(caseId) ?? [];
      const last = current[current.length - 1];
      // 同一阶段重复上报只保留最后一条，避免进度列表膨胀
      const next =
        last && last.stage === event.stage
          ? [...current.slice(0, -1), event]
          : [...current, event];
      return { progress: withMapEntry(state.progress, caseId, next) };
    }),

  setError: (caseId, error) =>
    set((state) => {
      const next = new Map(state.errors);
      if (error) {
        next.set(caseId, error);
      } else {
        next.delete(caseId);
      }
      return { errors: next };
    }),

  resetCase: (caseId) =>
    set((state) => {
      const progress = new Map(state.progress);
      const errors = new Map(state.errors);
      progress.delete(caseId);
      errors.delete(caseId);
      return { progress, errors };
    }),

  clear: () =>
    set({
      cases: new Map(),
      evidences: new Map(),
      progress: new Map(),
      errors: new Map(),
    }),
}));

export function selectCaseDetail(
  caseId: string
): (state: CaseState) => CaseDetail | null {
  return (state) => state.cases.get(caseId) ?? null;
}

// 空数组必须是稳定引用，否则 useSyncExternalStore 会因快照变化持续重渲染
const EMPTY_PROGRESS: CaseProgressEvent[] = [];

export function selectCaseProgress(
  caseId: string
): (state: CaseState) => CaseProgressEvent[] {
  return (state) => state.progress.get(caseId) ?? EMPTY_PROGRESS;
}

export function selectCaseError(
  caseId: string
): (state: CaseState) => CaseErrorPayload["error"] | null {
  return (state) => state.errors.get(caseId) ?? null;
}
