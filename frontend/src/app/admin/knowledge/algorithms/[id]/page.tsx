import type { Metadata } from "next";
import Link from "next/link";
import { Settings2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/shared/empty-state";
import { AlgorithmConfigView } from "@/features/admin-knowledge/algorithm-config-view";
import { mockAlgorithms } from "@/mocks/data";

export const metadata: Metadata = {
  title: "算法配置",
};

export default async function AlgorithmConfigPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const algorithm = mockAlgorithms.find((item) => item.id === id);

  if (!algorithm) {
    return (
      <div className="space-y-5">
        <PageHeader title="算法配置" description="调整检测算法的运行参数。" />
        <Card>
          <CardContent>
            <EmptyState
              icon={Settings2}
              title="算法不存在"
              description="该算法可能已下线，或链接地址有误。"
              action={
                <Button asChild variant="outline" size="sm">
                  <Link href="/admin/knowledge?tab=algorithms">返回算法列表</Link>
                </Button>
              }
            />
          </CardContent>
        </Card>
      </div>
    );
  }

  return <AlgorithmConfigView algorithm={algorithm} />;
}
