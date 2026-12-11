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

export function login(payload: LoginPayload): Promise<Session> {
  return apiFetch<Session>("/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function register(payload: RegisterPayload): Promise<Session> {
  return apiFetch<Session>("/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function logout(): Promise<void> {
  return apiFetch<void>("/auth/logout", {
    method: "POST",
    signal: AbortSignal.timeout(8000),
  });
}

export function getSession(): Promise<Session> {
  return apiFetch<Session>("/auth/session");
}
