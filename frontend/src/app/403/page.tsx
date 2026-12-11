"use client";

import Link from "next/link";
import { Home, LayoutDashboard, ShieldAlert } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Container } from "@/components/layout/container";
import { useSession } from "@/features/auth/session-context";

export default function ForbiddenPage() {
  const { user } = useSession();
  const workspaceHref =
    user?.role === "admin" ? "/admin/analytics" : "/user/chat";

  return (
    <main className="flex-1">
      <Container className="flex min-h-[calc(100vh-4rem)] flex-col items-center justify-center py-16 text-center">
        <div className="flex size-16 items-center justify-center rounded-2xl bg-destructive/10 text-destructive">
          <ShieldAlert className="size-8" />
        </div>
        <p className="mt-6 text-sm font-semibold tracking-widest text-destructive">
          403
        </p>
        <h1 className="mt-2 text-2xl font-semibold tracking-tight">
          你没有访问该页面的权限
        </h1>
        <p className="mt-2 max-w-md text-sm leading-relaxed text-muted-foreground">
          当前账号的角色与目标页面不匹配。请返回自己的工作台，或切换为具有相应权限的账号。
        </p>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <Button asChild>
            <Link href={workspaceHref}>
              <LayoutDashboard className="size-4" />
              返回我的工作台
            </Link>
          </Button>
          <Button asChild variant="outline">
            <Link href="/">
              <Home className="size-4" />
              返回首页
            </Link>
          </Button>
        </div>
      </Container>
    </main>
  );
}
