import { apiFetch, apiFetchPaged, dedupeInFlight, newRequestId } from "@/api/client";
import type { PagedEnvelope } from "@/types/common";
import type { Conversation } from "@/types/user/conversation";

function query(params: { cursor?: string; limit?: number }): string {
  const search = new URLSearchParams();
  if (params.cursor) search.set("cursor", params.cursor);
  if (params.limit) search.set("limit", String(params.limit));
  const value = search.toString();
  return value ? `?${value}` : "";
}

export function listConversations(params: {
  cursor?: string;
  limit?: number;
} = {}): Promise<PagedEnvelope<Conversation>> {
  const suffix = query(params);
  return dedupeInFlight(`conversations:${suffix}`, () =>
    apiFetchPaged<Conversation>(`/conversations${suffix}`)
  );
}

export function createConversation(title?: string): Promise<Conversation> {
  return apiFetch<Conversation>("/conversations", {
    method: "POST",
    headers: { "Idempotency-Key": newRequestId() },
    body: JSON.stringify(title ? { title } : {}),
  });
}

export function getConversation(id: string): Promise<Conversation> {
  return dedupeInFlight(`conversation:${id}`, () =>
    apiFetch<Conversation>(`/conversations/${id}`)
  );
}

export function renameConversation(
  id: string,
  title: string
): Promise<Conversation> {
  return apiFetch<Conversation>(`/conversations/${id}`, {
    method: "PATCH",
    body: JSON.stringify({ title }),
  });
}

/** 删除会话成功返回 204，无响应体。 */
export function deleteConversation(id: string): Promise<void> {
  return apiFetch<void>(`/conversations/${id}`, { method: "DELETE" });
}
