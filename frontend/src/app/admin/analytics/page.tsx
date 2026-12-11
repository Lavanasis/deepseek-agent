import type { Metadata } from "next";

import { AnalyticsView } from "@/features/admin-analytics/analytics-view";

export const metadata: Metadata = {
  title: "数据分析",
};

export default function AdminAnalyticsPage() {
  return <AnalyticsView />;
}
