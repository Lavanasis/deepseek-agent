import type { Metadata } from "next";
import { Suspense } from "react";
import { redirect } from "next/navigation";

import { AuthShell } from "@/features/auth/auth-shell";
import { getSession } from "@/features/auth/get-session";
import { LoginForm } from "@/features/auth/login-form";
import { Skeleton } from "@/components/ui/skeleton";

export const metadata: Metadata = {
  title: "登录",
};

export default async function LoginPage() {
  const result = await getSession();
  if (result.status === "authenticated") {
    redirect(
      result.session.user.role === "admin" ? "/admin/analytics" : "/user/chat"
    );
  }

  return (
    <AuthShell
      title="登录账号"
      description="使用你的账号登录，进入对应的工作台。"
      footer={null}
    >
      <Suspense
        fallback={
          <div className="space-y-4">
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-10 w-full" />
          </div>
        }
      >
        <LoginForm />
      </Suspense>
    </AuthShell>
  );
}
