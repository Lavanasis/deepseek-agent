import { API_BASE, apiFetch, dedupeInFlight } from "@/api/client";
import type { MediaAsset } from "@/types/user/media";

/** 上传图片：multipart 字段名固定为 `file`，后端按真实解码判定类型。 */
export function uploadImage(file: File): Promise<MediaAsset> {
  const form = new FormData();
  form.append("file", file);
  return apiFetch<MediaAsset>("/media/images", {
    method: "POST",
    body: form,
  });
}

export function getMedia(mediaId: string): Promise<MediaAsset> {
  return dedupeInFlight(`media:${mediaId}`, () =>
    apiFetch<MediaAsset>(`/media/${mediaId}`)
  );
}

export function mediaContentUrl(mediaId: string): string {
  return `${API_BASE}/media/${mediaId}/content`;
}
