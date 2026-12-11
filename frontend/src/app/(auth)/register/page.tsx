import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { AuthShell } from "@/features/auth/auth-shell";
import { getSession } from "@/features/auth/get-session";
import { RegisterForm } from "@/features/auth/register-form";

export const metadata: Metadata = {
  title: "注册",
};

export default async function RegisterPage() {
  const result = await getSession();
  if (result.status === "authenticated") {
    redirect(
      result.session.user.role === "admin" ? "/admin/analytics" : "/user/chat"
    );
  }

  return (
    <AuthShell
      title="创建账号"
      description="注册后即可进入用户工作台，开始检测与对话。"
      footer={null}
    >
      <RegisterForm />
    </AuthShell>
  );
}
