import type { Metadata } from "next";

import { CaseView } from "@/features/user/case/case-view";

export const metadata: Metadata = {
  title: "检测报告",
};

export default async function CasePage({
  params,
}: {
  params: Promise<{ caseId: string }>;
}) {
  const { caseId } = await params;
  return <CaseView caseId={caseId} />;
}
