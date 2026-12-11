import Link from "next/link";
import { FileQuestion, Home } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Container } from "@/components/layout/container";

export default function NotFound() {
  return (
    <main className="flex-1">
      <Container className="flex min-h-[calc(100vh-4rem)] flex-col items-center justify-center py-16 text-center">
        <div className="flex size-16 items-center justify-center rounded-2xl bg-muted text-muted-foreground">
          <FileQuestion className="size-8" />
        </div>
        <p className="mt-6 text-sm font-semibold tracking-widest text-muted-foreground">
          404
        </p>
        <h1 className="mt-2 text-2xl font-semibold tracking-tight">
          页面不存在
        </h1>
        <p className="mt-2 max-w-md text-sm leading-relaxed text-muted-foreground">
          你访问的页面可能已被移动或删除，请检查链接地址是否正确。
        </p>
        <Button asChild className="mt-8">
          <Link href="/">
            <Home className="size-4" />
            返回首页
          </Link>
        </Button>
      </Container>
    </main>
  );
}
