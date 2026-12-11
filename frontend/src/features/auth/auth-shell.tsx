import Link from "next/link";
import { Check, ScanFace, ShieldCheck, Sparkles } from "lucide-react";

import { Container } from "@/components/layout/container";

const highlights = [
  "图像与视频双算法检测，覆盖主流伪造类型",
  "检测结论附带置信度与算法版本，便于复核",
  "对话式解读报告，快速理解伪造特征",
];

export function AuthShell({
  title,
  description,
  children,
  footer,
}: {
  title: string;
  description: string;
  children: React.ReactNode;
  footer: React.ReactNode;
}) {
  return (
    <main className="flex-1">
      <Container className="grid min-h-[calc(100vh-4rem)] items-center gap-10 py-10 lg:grid-cols-2 lg:gap-16">
        <div className="relative hidden overflow-hidden rounded-2xl bg-gradient-to-br from-indigo-600 via-indigo-600 to-violet-700 p-10 text-white shadow-xl shadow-indigo-500/20 lg:block">
          <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_15%_10%,rgba(255,255,255,0.2),transparent_40%)]" />
          <div className="pointer-events-none absolute -right-16 -bottom-24 size-72 rounded-full border border-white/15" />
          <div className="pointer-events-none absolute -right-8 -bottom-40 size-96 rounded-full border border-white/10" />

          <div className="relative flex h-full flex-col">
            <div className="flex items-center gap-2.5">
              <span className="flex size-10 items-center justify-center rounded-xl bg-white/15 backdrop-blur">
                <ScanFace className="size-5" />
              </span>
              <span className="text-base font-semibold">人脸伪造检测助手</span>
            </div>

            <div className="mt-14 space-y-4">
              <div className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-xs font-medium text-indigo-50">
                <Sparkles className="size-3.5" />
                可信内容 · 从检测开始
              </div>
              <h2 className="text-3xl leading-snug font-semibold tracking-tight">
                让每一份检测结果
                <br />
                都有据可依
              </h2>
              <p className="max-w-sm text-sm leading-relaxed text-indigo-100">
                登录后即可上传图像与视频，获取检测结论、置信度与完整报告，并与知识助手继续对话。
              </p>
            </div>

            <ul className="mt-10 space-y-3">
              {highlights.map((item) => (
                <li key={item} className="flex items-start gap-2.5 text-sm text-indigo-50">
                  <span className="mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full bg-white/15">
                    <Check className="size-3" />
                  </span>
                  {item}
                </li>
              ))}
            </ul>

            <div className="mt-auto flex items-center gap-2 pt-10 text-xs text-indigo-200">
              <ShieldCheck className="size-4" />
              会话凭证仅保存在 HttpOnly Cookie 中
            </div>
          </div>
        </div>

        <div className="mx-auto w-full max-w-md">
          <div className="rounded-2xl border border-border/80 bg-card p-6 shadow-sm sm:p-8">
            <div className="mb-6 space-y-1.5">
              <Link
                href="/"
                className="mb-4 inline-flex items-center gap-2 text-sm text-muted-foreground transition-colors hover:text-foreground lg:hidden"
              >
                <span className="flex size-8 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-500 to-violet-600 text-white">
                  <ScanFace className="size-4" />
                </span>
                人脸伪造检测助手
              </Link>
              <h1 className="text-xl font-semibold tracking-tight">{title}</h1>
              <p className="text-sm text-muted-foreground">{description}</p>
            </div>
            {children}
            <div className="mt-6 text-center text-sm text-muted-foreground">
              {footer}
            </div>
          </div>
        </div>
      </Container>
    </main>
  );
}
