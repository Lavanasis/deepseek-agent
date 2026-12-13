import { apiFetch } from "@/api/client";
import type { Session } from "@/types/auth";

export interface LoginPayload {
  username: string;
  password: string;
}

export interface RegisterPayload {
  username: string;
  displayName: string;
  password: string;
}

/** 登录：创建登录会话 `POST /sessions`。 */
export function login(payload: LoginPayload): Promise<Session> {
  return apiFetch<Session>("/sessions", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

/** 注册：创建用户并同时建立会话 `POST /users`。 */
export function register(payload: RegisterPayload): Promise<Session> {
  return apiFetch<Session>("/users", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

/** 登出：删除当前会话 `DELETE /sessions/current`，成功为 204 空响应。 */
export function logout(): Promise<void> {
  return apiFetch<void>("/sessions/current", {
    method: "DELETE",
    signal: AbortSignal.timeout(8000),
  });
}

export function getSession(): Promise<Session> {
  return apiFetch<Session>("/sessions/current");
}
