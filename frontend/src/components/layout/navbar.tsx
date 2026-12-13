"use client";

import { useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { LogOut, ScanFace } from "lucide-react";
import { toast } from "sonner";

import { logout as logoutRequest } from "@/api/auth";
import { Button } from "@/components/ui/button";
import { Container } from "@/components/layout/container";
import { useSession } from "@/features/auth/session-context";
import { cn } from "@/lib/utils";

export function Navbar() {
  const pathname = usePathname();
  const router = useRouter();
  const { isAuthenticated, setSession } = useSession();
  const [loggingOut, setLoggingOut] = useState(false);

  const handleLogout = async () => {
    if (loggingOut) return;
    setLoggingOut(true);

    try {
      await logoutRequest();
      setSession(null);
      // 通过事件通知用户聊天模块清空自身状态，共享导航不直接依赖聊天 store
      window.dispatchEvent(new Event("auth:session-cleared"));
      // 整页跳转：绕过 App Router 客户端缓存，确保退出后绝不残留管理端/用户端页面
      window.location.replace("/");
    } catch {
      // 退出请求失败或超时也不能停留在受保护页面
      setSession(null);
      window.dispatchEvent(new Event("auth:session-cleared"));
      toast.error("退出请求未完成，已返回首页，请刷新确认登录状态");
      router.replace("/");
    } finally {
      setLoggingOut(false);
    }
  };

  return (
    <header className="sticky top-0 z-50 h-16 border-b border-border/70 bg-white/80 backdrop-blur-md">
      <Container className="flex h-full items-center justify-between gap-3">
        <Link href="/" className="flex min-w-0 items-center gap-2.5">
          <span className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 via-indigo-600 to-violet-600 text-white shadow-sm shadow-indigo-500/25">
            <ScanFace className="size-5" />
          </span>
          <span className="truncate text-[15px] font-semibold tracking-tight sm:text-base">
            人脸伪造检测助手
          </span>
        </Link>

        <nav className="flex shrink-0 items-center gap-1">
          {!isAuthenticated ? (
            <>
              <Button
                asChild
                variant="ghost"
                size="sm"
                className={cn(
                  "text-muted-foreground hover:text-foreground",
                  pathname === "/" && "text-foreground"
                )}
              >
                <Link href="/">首页</Link>
              </Button>
              <Button asChild variant="ghost" size="sm">
                <Link href="/login">登录</Link>
              </Button>
              <Button asChild size="sm" className="shadow-sm">
                <Link href="/register">注册</Link>
              </Button>
            </>
          ) : (
            <>
              <Button
                asChild
                variant="ghost"
                size="sm"
                className={cn(
                  "text-muted-foreground hover:text-foreground",
                  pathname === "/" && "text-foreground"
                )}
              >
                <Link href="/">首页</Link>
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={handleLogout}
                disabled={loggingOut}
                className="gap-1.5"
              >
                <LogOut className="size-3.5" />
                {loggingOut ? "退出中..." : "退出登录"}
              </Button>
            </>
          )}
        </nav>
      </Container>
    </header>
  );
}

export const navbarHeight = "h-16";
