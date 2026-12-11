"use client";

import { AlertTriangle } from "lucide-react";

import { Button } from "@/components/ui/button";

export default function Error({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="flex min-h-[calc(100vh-4rem)] items-center justify-center px-4">
      <div className="flex max-w-md flex-col items-center text-center">
        <div className="flex size-16 items-center justify-center rounded-2xl bg-destructive/10 text-destructive">
          <AlertTriangle className="size-8" />
        </div>
        <h1 className="mt-6 text-xl font-semibold tracking-tight">
          页面出现了问题
        </h1>
        <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
          {error.message || "加载过程中发生异常，请稍后重试。"}
        </p>
        <Button className="mt-6" onClick={reset}>
          重新加载
        </Button>
      </div>
    </div>
  );
}
