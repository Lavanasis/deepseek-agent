"use client";

/* eslint-disable @next/next/no-img-element */

import Link from "next/link";
import {
  ArrowRight,
  BookOpen,
  Check,
  FileText,
  ImageIcon,
  MessagesSquare,
  ScanSearch,
  ShieldCheck,
  Sparkles,
  UploadCloud,
  Video,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Container } from "@/components/layout/container";
import { useSession } from "@/features/auth/session-context";
import { placeholderImage } from "@/mocks/data";

const stats = [
  { label: "累计检测", value: "128,640" },
  { label: "今日检测", value: "1,024" },
  { label: "平均置信度", value: "91.6%" },
  { label: "算法版本", value: "v2.4.1" },
];

const capabilities = [
  {
    icon: ImageIcon,
    title: "图像伪造检测",
    description:
      "识别换脸、合成、重放等图像伪造手段，输出伪造结论与置信度。",
    points: ["频域特征分析", "边界伪影检测", "多算法交叉验证"],
    accent: "from-indigo-500 to-violet-500",
  },
  {
    icon: Video,
    title: "视频深度伪造检测",
    description:
      "针对视频中的时序不一致与唇形篡改，逐帧分析并定位可疑片段。",
    points: ["帧间光流分析", "时序一致性建模", "可疑片段定位"],
    accent: "from-sky-500 to-indigo-500",
  },
  {
    icon: MessagesSquare,
    title: "知识问答助手",
    description:
      "围绕检测结论与伪造知识进行对话，帮助快速理解每一份检测报告。",
    points: ["检测报告解读", "伪造知识科普", "图片随消息上传"],
    accent: "from-violet-500 to-fuchsia-500",
  },
];

const workflow = [
  {
    icon: UploadCloud,
    title: "上传媒体",
    description: "选择图片或视频，前端即时完成格式与大小校验。",
  },
  {
    icon: ScanSearch,
    title: "AI 检测",
    description: "调用图像或视频伪造检测算法，输出置信度与结论。",
  },
  {
    icon: FileText,
    title: "查看报告",
    description: "在检测记录中查看详情，并可就结论继续提问。",
  },
];

export function HomeView() {
  const { user, isAuthenticated } = useSession();
  const workspaceHref = user?.role === "admin" ? "/admin/analytics" : "/user/chat";

  return (
    <main className="flex-1">
      <section className="hero-glow relative overflow-hidden border-b border-border/60">
        <div className="grid-pattern pointer-events-none absolute inset-0" />
        <Container className="relative grid items-center gap-12 py-16 lg:grid-cols-[1.05fr_0.95fr] lg:py-24">
          <div className="space-y-7">
            <div className="inline-flex items-center gap-2 rounded-full border border-primary/20 bg-primary/5 px-3 py-1 text-xs font-medium text-primary">
              <Sparkles className="size-3.5" />
              AI 驱动 · 图像与视频全链路检测
            </div>
            <div className="space-y-4">
              <h1 className="text-3xl leading-tight font-bold tracking-tight sm:text-4xl lg:text-[2.75rem]">
                识别人脸伪造
                <br />
                <span className="text-gradient">守护内容真实</span>
              </h1>
              <p className="max-w-xl text-base leading-relaxed text-muted-foreground">
                面向换脸图像与深度伪造视频的检测平台。上传素材即可获得检测结论、
                置信度与算法版本，并通过对话进一步理解结果。
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              {isAuthenticated ? (
                <>
                  <Button asChild size="lg" className="gap-2 shadow-md shadow-indigo-500/20">
                    <Link href={workspaceHref}>
                      进入工作台
                      <ArrowRight className="size-4" />
                    </Link>
                  </Button>
                  <Button asChild size="lg" variant="outline">
                    <Link href={user?.role === "admin" ? "/admin/records" : "/user/chat"}>
                      查看检测记录
                    </Link>
                  </Button>
                </>
              ) : (
                <>
                  <Button asChild size="lg" className="gap-2 shadow-md shadow-indigo-500/20">
                    <Link href="/login">
                      立即登录
                      <ArrowRight className="size-4" />
                    </Link>
                  </Button>
                  <Button asChild size="lg" variant="outline">
                    <Link href="/register">免费注册</Link>
                  </Button>
                </>
              )}
              <Button asChild size="lg" variant="ghost" className="gap-1.5 text-muted-foreground">
                <Link href="#capabilities">
                  了解检测能力
                  <ArrowRight className="size-4" />
                </Link>
              </Button>
            </div>
          </div>

          <div className="relative mx-auto w-full max-w-md">
            <div className="absolute -inset-4 rounded-[28px] bg-gradient-to-br from-indigo-500/15 via-violet-500/10 to-transparent blur-2xl" />
            <div className="relative rounded-2xl border border-border/80 bg-card p-4 shadow-xl shadow-indigo-950/5">
              <div className="mb-3 flex items-center justify-between">
                <span className="text-sm font-medium">检测结果预览</span>
                <span className="inline-flex items-center gap-1 rounded-md bg-destructive/10 px-2 py-0.5 text-xs font-medium text-destructive">
                  <ShieldCheck className="size-3" />
                  伪造
                </span>
              </div>
              <div className="overflow-hidden rounded-xl border border-border/70">
                <img
                  src={placeholderImage("待检测人像", "#4f46e5", "#a855f7")}
                  alt="待检测人像示例"
                  className="h-44 w-full object-cover"
                />
              </div>
              <div className="mt-4 space-y-3">
                <div className="flex items-center justify-between text-sm">
                  <span className="text-muted-foreground">伪造置信度</span>
                  <span className="font-semibold text-destructive">94.2%</span>
                </div>
                {[
                  { label: "频域异常", value: 92 },
                  { label: "边缘伪影", value: 87 },
                  { label: "光照一致性", value: 74 },
                ].map((item) => (
                  <div key={item.label} className="space-y-1.5">
                    <div className="flex items-center justify-between text-xs text-muted-foreground">
                      <span>{item.label}</span>
                      <span>{item.value}%</span>
                    </div>
                    <div className="h-1.5 overflow-hidden rounded-full bg-secondary">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-violet-500"
                        style={{ width: `${item.value}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
              <div className="mt-4 flex items-center justify-between rounded-lg bg-muted/60 px-3 py-2 text-xs text-muted-foreground">
                <span>算法：人脸图像伪造检测</span>
                <span>耗时 1.26s</span>
              </div>
            </div>
          </div>
        </Container>
      </section>

      <section className="border-b border-border/60 bg-card/60">
        <Container className="grid grid-cols-2 divide-border/60 py-6 sm:grid-cols-4 sm:divide-x">
          {stats.map((stat) => (
            <div key={stat.label} className="px-2 py-2 text-center">
              <p className="text-xl font-semibold tracking-tight sm:text-2xl">
                {stat.value}
              </p>
              <p className="mt-1 text-xs text-muted-foreground sm:text-sm">
                {stat.label}
              </p>
            </div>
          ))}
        </Container>
      </section>

      <section id="capabilities" className="py-16 lg:py-20">
        <Container className="space-y-10">
          <div className="mx-auto max-w-2xl space-y-3 text-center">
            <h2 className="text-2xl font-semibold tracking-tight sm:text-3xl">
              覆盖图像与视频的检测能力
            </h2>
            <p className="text-sm leading-relaxed text-muted-foreground sm:text-base">
              两类检测算法协同工作，结合知识问答，形成从检测到解释的完整闭环。
            </p>
          </div>
          <div className="grid gap-5 md:grid-cols-3">
            {capabilities.map((item) => (
              <div
                key={item.title}
                className="group rounded-xl border border-border/80 bg-card p-6 shadow-sm transition-all hover:-translate-y-0.5 hover:border-primary/30 hover:shadow-md"
              >
                <div
                  className={`mb-5 flex size-11 items-center justify-center rounded-xl bg-gradient-to-br ${item.accent} text-white shadow-sm`}
                >
                  <item.icon className="size-5" />
                </div>
                <h3 className="text-base font-semibold">{item.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                  {item.description}
                </p>
                <ul className="mt-4 space-y-2">
                  {item.points.map((point) => (
                    <li
                      key={point}
                      className="flex items-center gap-2 text-sm text-muted-foreground"
                    >
                      <Check className="size-3.5 text-primary" />
                      {point}
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </Container>
      </section>

      <section className="border-y border-border/60 bg-card/50 py-16 lg:py-20">
        <Container className="space-y-10">
          <div className="mx-auto max-w-2xl space-y-3 text-center">
            <h2 className="text-2xl font-semibold tracking-tight sm:text-3xl">
              三步完成一次检测
            </h2>
            <p className="text-sm text-muted-foreground sm:text-base">
              无需复杂配置，上传素材即可获得可信赖的检测结论。
            </p>
          </div>
          <div className="relative grid gap-6 md:grid-cols-3">
            <div className="pointer-events-none absolute top-9 left-[16%] hidden h-px w-[68%] bg-gradient-to-r from-border via-primary/40 to-border md:block" />
            {workflow.map((step, index) => (
              <div key={step.title} className="relative text-center">
                <div className="relative z-10 mx-auto flex size-[72px] items-center justify-center rounded-2xl border border-border/80 bg-card shadow-sm">
                  <step.icon className="size-6 text-primary" />
                </div>
                <div className="mt-5 space-y-2">
                  <div className="text-xs font-semibold tracking-widest text-primary">
                    步骤 {index + 1}
                  </div>
                  <h3 className="text-base font-semibold">{step.title}</h3>
                  <p className="mx-auto max-w-xs text-sm leading-relaxed text-muted-foreground">
                    {step.description}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </Container>
      </section>

      <section className="py-16">
        <Container>
          <div className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-indigo-600 via-indigo-600 to-violet-600 px-6 py-12 text-center text-white shadow-xl shadow-indigo-500/20 sm:px-12">
            <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_20%_20%,rgba(255,255,255,0.16),transparent_45%)]" />
            <div className="relative mx-auto max-w-xl space-y-4">
              <h2 className="text-2xl font-semibold tracking-tight sm:text-3xl">
                开始你的第一次伪造检测
              </h2>
              <p className="text-sm leading-relaxed text-indigo-100 sm:text-base">
                注册后即可进入工作台，上传图片或视频，获取检测结论与详细报告。
              </p>
              <div className="flex flex-wrap justify-center gap-3 pt-2">
                <Button
                  asChild
                  size="lg"
                  className="bg-white text-indigo-700 hover:bg-white/90"
                >
                  <Link href={isAuthenticated ? workspaceHref : "/register"}>
                    {isAuthenticated ? "进入工作台" : "免费注册"}
                    <ArrowRight className="size-4" />
                  </Link>
                </Button>
                <Button
                  asChild
                  size="lg"
                  variant="outline"
                  className="border-white/40 bg-white/10 text-white hover:bg-white/20 hover:text-white"
                >
                  <Link href="/user/chat">
                    <BookOpen className="size-4" />
                    了解知识库
                  </Link>
                </Button>
              </div>
            </div>
          </div>
        </Container>
      </section>

      <footer className="border-t border-border/60 bg-card/60 py-8">
        <Container className="flex flex-col items-center justify-between gap-3 text-xs text-muted-foreground sm:flex-row">
          <p>© 2026 人脸伪造检测助手 · 仅用于学习与研究</p>
          <p>检测结果仅供参考，最终结论请结合人工复核</p>
        </Container>
      </footer>
    </main>
  );
}
