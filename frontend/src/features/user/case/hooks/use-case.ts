"use client";

import { useCallback, useEffect, useState } from "react";

import { ApiError } from "@/api/client";
import { getCase } from "@/api/user/cases";
import { selectCaseDetail, useCaseStore } from "@/stores/case-store";

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "加载检测结果失败，请稍后重试";
}

export function useCase(caseId: string) {
  const detail = useCaseStore(selectCaseDetail(caseId));
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    try {
      const data = await getCase(caseId);
      useCaseStore.getState().upsertDetail(data);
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

  return { detail, loading, error, reload };
}
