import Link from "next/link";
import Image from "next/image";
import { MessageSquareText } from "lucide-react";

import { mediaContentUrl } from "@/api/user/media";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { CaseStatus, DetectionCase } from "@/types/user/case";

const STATUS_MAP: Record<
  CaseStatus,
  { label: string; variant: "default" | "secondary" | "success" | "destructive" }
> = {
  registered: { label: "排队中", variant: "secondary" },
  analyzing: { label: "分析中", variant: "default" },
  ready: { label: "已完成", variant: "success" },
  failed: { label: "分析失败", variant: "destructive" },
};

export function CaseHeader({ caseItem }: { caseItem: DetectionCase }) {
  const status = STATUS_MAP[caseItem.status] ?? STATUS_MAP.registered;

  return (
    <header className="flex flex-wrap items-center justify-between gap-3 border-b border-border/70 bg-card/70 px-4 py-3 backdrop-blur sm:px-6">
      <div className="flex min-w-0 items-center gap-3">
        <Image
          src={mediaContentUrl(caseItem.mediaId)}
          alt="检测媒体"
          width={40}
          height={40}
          unoptimized
          className="size-10 shrink-0 rounded-lg border border-border/70 object-cover"
        />
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <h1 className="text-sm font-semibold">检测报告</h1>
            <Badge variant={status.variant}>{status.label}</Badge>
          </div>
          <p className="mt-0.5 truncate text-xs text-muted-foreground">
            {caseItem.id} · 媒体 {caseItem.mediaId}
          </p>
        </div>
      </div>
      <Button asChild variant="outline" size="sm">
        <Link href={`/user/chat/${caseItem.conversationId}`}>
          <MessageSquareText className="size-3.5" />
          返回对话
        </Link>
      </Button>
    </header>
  );
}
