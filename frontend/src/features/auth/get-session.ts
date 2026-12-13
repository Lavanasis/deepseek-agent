import { cookies } from "next/headers";
import { cache } from "react";

import type { Session } from "@/types/auth";
import type { ApiEnvelope } from "@/types/common";

const API_INTERNAL_URL = (
  process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000/api/v1"
).replace(/\/$/, "");
const SESSION_COOKIE_NAME = process.env.SESSION_COOKIE_NAME ?? "session_id";

export type ServerSessionResult =
  | { status: "authenticated"; session: Session }
  | { status: "unauthenticated" }
  | { status: "error" };

/**
 * 服务端读取会话：透传 Cookie 调用 FastAPI，单次渲染内用 React cache 去重。
 * 后端 401 视为未登录，5xx/超时视为服务异常，交给 L2 展示降级页。
 */
export const getSession = cache(async (): Promise<ServerSessionResult> => {
  const cookieStore = await cookies();
  const token = cookieStore.get(SESSION_COOKIE_NAME)?.value;
  if (!token) {
    return { status: "unauthenticated" };
  }

  try {
    const response = await fetch(`${API_INTERNAL_URL}/sessions/current`, {
      headers: { cookie: `${SESSION_COOKIE_NAME}=${token}` },
      cache: "no-store",
      signal: AbortSignal.timeout(3000),
    });

    if (response.status === 401) {
      return { status: "unauthenticated" };
    }
    if (!response.ok) {
      return { status: "error" };
    }

    const body = (await response.json()) as ApiEnvelope<Session>;
    return { status: "authenticated", session: body.data };
  } catch {
    return { status: "error" };
  }
});
