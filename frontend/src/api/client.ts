import { ApiCode } from "@/api/codes";
import type { ApiErrorBody, ApiResponse } from "@/types/common";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "/api/v1";

export { API_BASE };

function fallbackCode(status: number): number {
  switch (status) {
    case 401:
      return ApiCode.AUTH_REQUIRED;
    case 403:
      return ApiCode.FORBIDDEN;
    case 404:
      return ApiCode.NOT_FOUND;
    case 405:
      return ApiCode.METHOD_NOT_ALLOWED;
    case 409:
      return ApiCode.BUSINESS_CONFLICT;
    case 429:
      return ApiCode.RATE_LIMITED;
    default:
      return status >= 500 ? ApiCode.INTERNAL_ERROR : ApiCode.VALIDATION_ERROR;
  }
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: number;
  readonly data?: unknown;
  readonly retryAfter: string | null;

  constructor(
    status: number,
    body: Partial<ApiErrorBody>,
    retryAfter: string | null = null
  ) {
    super(body.message ?? "请求失败");
    this.name = "ApiError";
    this.status = status;
    this.code = body.code ?? fallbackCode(status);
    this.data = body.data;
    this.retryAfter = retryAfter;
  }
}

function emitSessionExpired(): void {
  if (typeof window === "undefined") return;
  window.dispatchEvent(new Event("auth:session-expired"));
}

/** 流式接口无法复用 apiFetch 的解包逻辑，但需要同样的 401 处理。 */
export function notifySessionExpired(): void {
  emitSessionExpired();
}

/** 将非 2xx 响应归一化为 ApiError，供流式接口复用。 */
export async function toApiError(response: Response): Promise<ApiError> {
  const body = await parseBody(response);
  return new ApiError(
    response.status,
    (body ?? {}) as Partial<ApiErrorBody>,
    response.headers.get("Retry-After")
  );
}

function buildHeaders(init: RequestInit): Headers {
  const headers = new Headers(init.headers);
  const isFormData =
    typeof FormData !== "undefined" && init.body instanceof FormData;
  if (init.body && !isFormData && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  return headers;
}

async function parseBody(response: Response): Promise<unknown> {
  if (response.status === 204) return undefined;
  const text = await response.text();
  if (!text) return undefined;
  try {
    return JSON.parse(text);
  } catch {
    return text;
  }
}

/**
 * 统一请求入口：同源 Cookie、错误归一化。
 * 后续 SSE 流式对话可复用其中的鉴权与错误处理逻辑。
 */
export async function apiFetch<T>(
  path: string,
  init: RequestInit = {}
): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    method: init.method ?? "GET",
    credentials: "include",
    headers: buildHeaders(init),
  });

  const body = await parseBody(response);

  if (!response.ok) {
    if (response.status === 401 && !path.startsWith("/auth/")) {
      emitSessionExpired();
    }
    throw new ApiError(
      response.status,
      (body ?? {}) as Partial<ApiErrorBody>,
      response.headers.get("Retry-After")
    );
  }

  if (body === undefined) {
    return undefined as T;
  }

  return (body as ApiResponse<T>).data;
}
