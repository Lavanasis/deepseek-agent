"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import { ApiError } from "@/api/client";
import { getCase, getEvidence } from "@/api/user/cases";
import { selectCaseDetail, useCaseStore } from "@/stores/case-store";
import type { Evidence } from "@/types/user/evidence";

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "加载检测结果失败，请稍后重试";
}

export function useCase(caseId: string) {
  const detail = useCaseStore(selectCaseDetail(caseId));
  const evidenceMap = useCaseStore((state) => state.evidences);
  const evidences = useMemo(() => {
    if (!detail) return [];
    return detail.evidenceIds
      .map((id) => evidenceMap.get(id))
      .filter((item): item is Evidence => Boolean(item));
  }, [detail, evidenceMap]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    try {
      const data = await getCase(caseId);
      const store = useCaseStore.getState();
      store.upsertDetail(data);
      const missing = data.evidenceIds.filter(
        (id) => !store.evidences.has(id)
      );
      const loaded = await Promise.all(
        missing.map((id) => getEvidence(id).catch(() => null))
      );
      loaded.forEach((item) => {
        if (item) useCaseStore.getState().upsertEvidence(item);
      });
      setError(null);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [caseId]);

  useEffect(() => {
    void reload();
  }, [reload]);

  return { detail, evidences, loading, error, reload };
}
