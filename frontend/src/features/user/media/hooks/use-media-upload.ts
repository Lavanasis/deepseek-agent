"use client";

import { useCallback, useRef, useState } from "react";
import { useRouter } from "next/navigation";

import { ApiError } from "@/api/client";
import { createCase } from "@/api/user/cases";
import { createConversation } from "@/api/user/conversations";
import { uploadImage } from "@/api/user/media";

export type UploadStage = "idle" | "uploading" | "preparing" | "done";

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "上传失败，请稍后重试";
}

export function useMediaUpload() {
  const router = useRouter();
  const busyRef = useRef(false);
  const [stage, setStage] = useState<UploadStage>("idle");
  const [error, setError] = useState<string | null>(null);

  const submit = useCallback(
    async (file: File) => {
      if (busyRef.current) return;
      busyRef.current = true;
      setError(null);
      setStage("uploading");
      try {
        const media = await uploadImage(file);
        setStage("preparing");
        const title = `检测：${file.name}`.slice(0, 60);
        const conversation = await createConversation(title);
        const detection = await createCase(conversation.id, media.id);
        setStage("done");
        router.push(`/user/cases/${detection.id}`);
      } catch (err) {
        setError(errorMessage(err));
        setStage("idle");
      } finally {
        busyRef.current = false;
      }
    },
    [router]
  );

  const reset = useCallback(() => {
    setError(null);
    setStage("idle");
  }, []);

  return { stage, error, submit, reset };
}
