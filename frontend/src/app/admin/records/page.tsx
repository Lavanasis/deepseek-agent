import type { Metadata } from "next";

import { RecordsView } from "@/features/admin-records/records-view";

export const metadata: Metadata = {
  title: "检测记录",
};

export default function AdminRecordsPage() {
  return <RecordsView />;
}
