import type { Metadata } from "next";
import Link from "next/link";
import { FileQuestion } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/shared/empty-state";
import { ArticleForm } from "@/features/admin-knowledge/article-form";
import { mockArticles } from "@/mocks/data";

export const metadata: Metadata = {
  title: "编辑文章",
};

export default async function EditArticlePage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const article = mockArticles.find((item) => item.id === id);

  if (!article) {
    return (
      <div className="space-y-5">
        <PageHeader title="编辑文章" description="修改知识文章内容。" />
        <Card>
          <CardContent>
            <EmptyState
              icon={FileQuestion}
              title="文章不存在"
              description="该文章可能已被删除，或链接地址有误。"
              action={
                <Button asChild variant="outline" size="sm">
                  <Link href="/admin/knowledge">返回文章列表</Link>
                </Button>
              }
            />
          </CardContent>
        </Card>
      </div>
    );
  }

  return <ArticleForm article={article} />;
}
