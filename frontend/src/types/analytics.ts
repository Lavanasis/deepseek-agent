import type { DetectionResult } from "./detection";

export type AnalyticsRange = "7d" | "30d";

export interface AnalyticsSummary {
  totalCount: number;
  todayCount: number;
  fakeRate: number;
  avgConfidence: number;
  trend: Array<{ date: string; total: number; fake: number }>;
  distribution: Array<{ result: DetectionResult; count: number }>;
  byAlgorithm: Array<{ algorithmId: string; name: string; count: number }>;
}
