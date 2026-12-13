"use client";

import { Link2 } from "lucide-react";

import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

/** 视频直链属于 P3，本期保留入口与限制说明，不发起请求。 */
export function VideoUrlForm() {
  return (
    <div className="space-y-2 opacity-60">
      <Label htmlFor="video-url" className="flex items-center gap-1.5">
        <Link2 className="size-3.5" />
        视频直链
      </Label>
      <Input
        id="video-url"
        disabled
        placeholder="https://cdn.example.com/clip.mp4"
      />
      <p className="text-xs text-muted-foreground">
        视频检测将在 P3 开放，仅支持 mp4 直链；B 站、抖音等平台页暂不支持。
      </p>
    </div>
  );
}
