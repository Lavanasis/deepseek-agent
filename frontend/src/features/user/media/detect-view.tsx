"use client";

import { useState } from "react";
import { ScanFace, ShieldCheck } from "lucide-react";

import { Button } from "@/components/ui/button";
import { MediaUploader } from "@/features/user/media/components/media-uploader";
import { VideoUrlForm } from "@/features/user/media/components/video-url-form";
import { useMediaUpload } from "@/features/user/media/hooks/use-media-upload";

const STAGE_LABELS: Record<string, string> = {
  uploading: "正在上传图片…",
  preparing: "正在创建检测任务…",
  done: "即将进入报告页…",
};

export function DetectView() {
  const [file, setFile] = useState<File | null>(null);
  const { stage, error, submit } = useMediaUpload();
  const busy = stage === "uploading" || stage === "preparing";

  return (
    <div className="thin-scrollbar h-full overflow-y-auto">
      <div className="mx-auto w-full max-w-3xl px-6 py-10">
        <div className="flex items-start gap-3">
          <span className="flex size-11 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-500 to-violet-600 text-white shadow-lg shadow-indigo-500/25">
            <ScanFace className="size-5" />
          </span>
          <div>
            <h1 className="text-xl font-semibold tracking-tight">
              新建人脸鉴伪检测
            </h1>
            <p className="mt-1 text-sm leading-relaxed text-muted-foreground">
              上传一张人脸图片，系统会调用算法 1 输出伪造概率与结构化证据。
              本期只做单算法判断，结论仅用于技术分析。
            </p>
          </div>
        </div>

        <div className="mt-8 space-y-5 rounded-2xl border border-border/80 bg-card p-5 shadow-sm">
          <MediaUploader file={file} disabled={busy} onSelect={setFile} />
          <VideoUrlForm />
        </div>

        {error && (
          <p className="mt-4 rounded-lg border border-destructive/20 bg-destructive/5 px-4 py-3 text-sm text-destructive">
            {error}
          </p>
        )}

        <div className="mt-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
            <ShieldCheck className="size-3.5" />
            原始媒体默认保留 7 天；报告不含身份结论，不作为司法证据。
          </p>
          <Button
            size="lg"
            disabled={!file || busy}
            onClick={() => file && void submit(file)}
          >
            {busy ? STAGE_LABELS[stage] ?? "处理中…" : "开始检测"}
          </Button>
        </div>
      </div>
    </div>
  );
}
