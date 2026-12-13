/** 成功响应只允许 data / meta，失败响应只有 error（与 Agent.md 第 4 节一致）。 */

export interface ApiEnvelope<T> {
  data: T;
}

export interface PageMeta {
  nextCursor: string | null;
}

export interface PagedEnvelope<T> {
  data: T[];
  meta: PageMeta;
}

export interface ApiErrorDetail {
  code: string;
  message: string;
  details?: unknown;
}

export interface ApiErrorBody {
  error: ApiErrorDetail;
}
