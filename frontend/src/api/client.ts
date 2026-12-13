import { ApiCode } from "@/api/codes";
import type {
  ApiErrorBody,
  ApiEnvelope,
  PagedEnvelope,
  PageMeta,
} from "@/types/common";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "/api/v1";

export { API_BASE };

/** 这些路径的 401 属于业务失败（如密码错误），不应触发全局掉线处理。 */
const SESSION_EXEMPT_PREFIXES = ["/sessions", "/users"];

function fallbackCode(status: number): string {
  switch (status) {
    case 400:
    case 422:
      return ApiCode.VALIDATION_FAILED;
    case 401:
      return ApiCode.AUTH_REQUIRED;
    case 403:
      return ApiCode.FORBIDDEN;
    case 404:
      return ApiCode.RESOURCE_NOT_FOUND;
    case 405:
      return ApiCode.METHOD_NOT_ALLOWED;
    case 409:
      return ApiCode.CONFLICT;
    case 413:
      return ApiCode.PAYLOAD_TOO_LARGE;
    case 429:
      return ApiCode.RATE_LIMITED;
    case 503:
      return ApiCode.LLM_UNAVAILABLE;
    case 504:
      return ApiCode.LLM_TIMEOUT;
    default:
      return status >= 500 ? ApiCode.INTERNAL_ERROR : ApiCode.VALIDATION_FAILED;
  }
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details?: unknown;
  readonly retryAfter: string | null;

  constructor(
    status: number,
    body: Partial<ApiErrorBody>,
    retryAfter: string | null = null
  ) {
    super(body.error?.message ?? "请求失败");
    this.name = "ApiError";
    this.status = status;
    this.code = body.error?.code ?? fallbackCode(status);
    this.details = body.error?.details;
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

/** 生成幂等键 / 客户端消息 ID，用于流式触发接口的重复请求去重。 */
export function newRequestId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `${Date.now()}_${Math.random().toString(16).slice(2)}`;
}

/** 同一个 key 的在途 GET 只发一次，避免 StrictMode 二次挂载等同参数请求重复发送。 */
const inflightRequests = new Map<string, Promise<unknown>>();

export function dedupeInFlight<T>(
  key: string,
  factory: () => Promise<T>
): Promise<T> {
  const existing = inflightRequests.get(key);
  if (existing) return existing as Promise<T>;
  const request = factory().finally(() => {
    inflightRequests.delete(key);
  });
  inflightRequests.set(key, request);
  return request;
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

async function requestJson(
  path: string,
  init: RequestInit = {}
): Promise<unknown> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    method: init.method ?? "GET",
    credentials: "include",
    headers: buildHeaders(init),
  });

  const body = await parseBody(response);

  if (!response.ok) {
    const isSessionEndpoint = SESSION_EXEMPT_PREFIXES.some((prefix) =>
      path.startsWith(prefix)
    );
    if (response.status === 401 && !isSessionEndpoint) {
      emitSessionExpired();
    }
    throw new ApiError(
      response.status,
      (body ?? {}) as Partial<ApiErrorBody>,
      response.headers.get("Retry-After")
    );
  }

  return body;
}

/** 统一请求入口：同源 Cookie、错误归一化，返回成功响应的 `data`。 */
export async function apiFetch<T>(
  path: string,
  init: RequestInit = {}
): Promise<T> {
  const body = await requestJson(path, init);
  if (body === undefined) {
    return undefined as T;
  }
  return (body as ApiEnvelope<T>).data;
}

/** 列表请求入口：返回 `data` 数组与 `meta` 分页信息。 */
export async function apiFetchPaged<T>(
  path: string,
  init: RequestInit = {}
): Promise<{ data: T[]; meta: PageMeta }> {
  const body = (await requestJson(path, init)) as PagedEnvelope<T> | undefined;
  return {
    data: body?.data ?? [],
    meta: body?.meta ?? { nextCursor: null },
  };
}
