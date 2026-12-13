"use client";

import { useEffect, useState } from "react";

import { cn } from "@/lib/utils";

export function MediaPreview({
  file,
  className,
}: {
  file: File;
  className?: string;
}) {
  const [url, setUrl] = useState<string | null>(null);

  useEffect(() => {
    const objectUrl = URL.createObjectURL(file);
    setUrl(objectUrl);
    return () => URL.revokeObjectURL(objectUrl);
  }, [file]);

  if (!url) return null;

  return (
    <div
      className={cn(
        "overflow-hidden rounded-xl border border-border/70 bg-muted",
        className
      )}
    >
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={url}
        alt={file.name}
        className="max-h-72 w-full object-contain"
      />
    </div>
  );
}
