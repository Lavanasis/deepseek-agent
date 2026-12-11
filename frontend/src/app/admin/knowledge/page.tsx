import type { Metadata } from "next";

import { KnowledgeView } from "@/features/admin-knowledge/knowledge-view";

export const metadata: Metadata = {
  title: "知识文章",
};

export default async function AdminKnowledgePage({
  searchParams,
}: {
  searchParams: Promise<{ tab?: string }>;
}) {
  const { tab } = await searchParams;
  const initialTab = tab === "algorithms" ? "algorithms" : "articles";

  return <KnowledgeView initialTab={initialTab} />;
}
