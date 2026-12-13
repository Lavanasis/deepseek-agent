"use client";

import { useCallback } from "react";

import { ErrorState } from "@/components/shared/error-state";
import { LoadingState } from "@/components/shared/loading-state";
import { AnalysisProgress } from "@/features/user/case/analysis-progress";
import { CaseChatPanel } from "@/features/user/case/case-chat-panel";
import { CaseHeader } from "@/features/user/case/case-header";
import { useCase } from "@/features/user/case/hooks/use-case";
import { useCaseEvents } from "@/features/user/case/hooks/use-case-events";
import { ReportView } from "@/features/user/report/report-view";
import {
  selectCaseError,
  selectCaseProgress,
  useCaseStore,
} from "@/stores/case-store";

export function CaseView({ caseId }: { caseId: string }) {
  const { detail, evidences, loading, error, reload } = useCase(caseId);
  const progress = useCaseStore(selectCaseProgress(caseId));
  const caseError = useCaseStore(selectCaseError(caseId));

  const handleTerminal = useCallback(() => {
    void reload();
  }, [reload]);

  // 报告已完成时不再建立事件流，避免多余的 SSE 订阅（以及被浏览器记为「已取消」）
  const analyzing =
    detail?.case.status === "registered" || detail?.case.status === "analyzing";

  useCaseEvents(caseId, { onTerminal: handleTerminal, enabled: analyzing });

  if (loading && !detail) {
    return (
      <div className="thin-scrollbar h-full overflow-y-auto p-6">
        <LoadingState />
      </div>
    );
  }

  if (!detail) {
    return (
      <div className="flex h-full items-center justify-center">
        <ErrorState
          title="报告加载失败"
          description={error ?? "未找到该检测任务"}
          onRetry={reload}
        />
      </div>
    );
  }

  const { case: caseItem, report } = detail;
  const failed = caseItem.status === "failed";

  return (
    <div className="flex h-full min-h-0 flex-col">
      <CaseHeader caseItem={caseItem} />
      <div className="thin-scrollbar min-h-0 flex-1 overflow-y-auto">
        <div className="mx-auto w-full max-w-6xl space-y-5 px-4 py-5 sm:px-6">
          {analyzing && <AnalysisProgress events={progress} />}

          {failed && (
            <ErrorState
              title="分析未完成"
              description={
                caseError?.message ??
                caseItem.errorMessage ??
                "算法服务暂不可用，请稍后重试。"
              }
              onRetry={() => window.location.reload()}
            />
          )}

          {!analyzing && !failed && report && (
            <>
              <ReportView
                caseItem={caseItem}
                report={report}
                evidences={evidences}
              />
              <CaseChatPanel conversationId={caseItem.conversationId} />
            </>
          )}

          {!analyzing && !failed && !report && (
            <ErrorState
              title="报告尚未生成"
              description="检测任务已完成登记，但暂时没有可展示的报告。"
              onRetry={reload}
            />
          )}

          {error && detail && (
            <p className="text-xs text-destructive">
              刷新报告失败：{error}
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
