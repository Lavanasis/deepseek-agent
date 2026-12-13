import { API_BASE, apiFetch, dedupeInFlight, newRequestId } from "@/api/client";
import type { CaseDetail, DetectionCase } from "@/types/user/case";
import type { Evidence } from "@/types/user/evidence";

/** 创建 case：202 受理后由 SSE 推送进度，报告异步生成。 */
export function createCase(
  conversationId: string,
  mediaId: string
): Promise<DetectionCase> {
  return apiFetch<DetectionCase>(
    `/conversations/${conversationId}/cases`,
    {
      method: "POST",
      headers: { "Idempotency-Key": newRequestId() },
      body: JSON.stringify({ mediaId }),
    }
  );
}

export function getCase(caseId: string): Promise<CaseDetail> {
  return dedupeInFlight(`case:${caseId}`, () =>
    apiFetch<CaseDetail>(`/cases/${caseId}`)
  );
}

export function getEvidence(evidenceId: string): Promise<Evidence> {
  return dedupeInFlight(`evidence:${evidenceId}`, () =>
    apiFetch<Evidence>(`/evidence/${evidenceId}`)
  );
}

/** 算法 1 实际裁剪并送入模型的人脸图。 */
export function caseFaceCropUrl(caseId: string): string {
  return `${API_BASE}/cases/${caseId}/face-crop`;
}
