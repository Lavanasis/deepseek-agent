import { redirect } from "next/navigation";

import { Container } from "@/components/layout/container";
import { ErrorState } from "@/components/shared/error-state";
import { AdminShell } from "@/features/admin/admin-shell";
import { getSession } from "@/features/auth/get-session";

export default async function AdminLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const result = await getSession();

  if (result.status === "unauthenticated") {
    redirect("/login?redirect=/admin");
  }

  if (result.status === "error") {
    return (
      <Container className="py-16">
        <ErrorState
          title="服务暂时不可用"
          description="会话服务连接失败，请稍后刷新重试。"
        />
      </Container>
    );
  }

  if (result.session.user.role !== "admin") {
    redirect("/403");
  }

  return <AdminShell>{children}</AdminShell>;
}
