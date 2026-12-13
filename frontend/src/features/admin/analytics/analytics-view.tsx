"use client";

import { useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  CalendarDays,
  Gauge,
  ScanSearch,
  ShieldAlert,
  TrendingUp,
} from "lucide-react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { PageHeader } from "@/components/layout/page-header";
import { getAnalyticsSummary } from "@/mocks/data";
import { cn, formatPercent } from "@/lib/utils";
import type { AnalyticsRange } from "@/types/analytics";

const rangeOptions: Array<{ value: AnalyticsRange; label: string }> = [
  { value: "7d", label: "近 7 天" },
  { value: "30d", label: "近 30 天" },
];

export function AnalyticsView() {
  const [range, setRange] = useState<AnalyticsRange>("7d");
  const [loading, setLoading] = useState(false);

  const summary = useMemo(() => getAnalyticsSummary(range), [range]);

  const handleRangeChange = (next: AnalyticsRange) => {
    if (next === range) return;
    setLoading(true);
    setRange(next);
    window.setTimeout(() => setLoading(false), 420);
  };

  const kpis = [
    {
      label: "总检测数",
      value: summary.totalCount.toLocaleString(),
      icon: ScanSearch,
      hint: `近 ${range === "7d" ? 7 : 30} 天累计`,
      tone: "text-primary bg-primary/10",
    },
    {
      label: "今日检测",
      value: summary.todayCount.toLocaleString(),
      icon: CalendarDays,
      hint: "较昨日 +12.4%",
      tone: "text-sky-600 bg-sky-100",
    },
    {
      label: "伪造占比",
      value: formatPercent(summary.fakeRate),
      icon: ShieldAlert,
      hint: "含图像与视频",
      tone: "text-destructive bg-destructive/10",
    },
    {
      label: "平均置信度",
      value: formatPercent(summary.avgConfidence),
      icon: Gauge,
      hint: "模型整体表现",
      tone: "text-emerald-600 bg-emerald-100",
    },
  ];

  const pieData = summary.distribution.map((item) => ({
    name: item.result === "real" ? "真实" : "伪造",
    value: item.count,
    color: item.result === "real" ? "#16a34a" : "#dc2626",
  }));

  return (
    <div className="space-y-6">
      <PageHeader
        title="数据分析"
        description="查看检测量、伪造占比与算法表现的聚合数据。"
        actions={
          <div className="inline-flex items-center gap-1 rounded-lg border border-border bg-card p-1 shadow-sm">
            {rangeOptions.map((option) => (
              <button
                key={option.value}
                type="button"
                onClick={() => handleRangeChange(option.value)}
                className={cn(
                  "rounded-md px-3 py-1.5 text-sm font-medium transition-colors",
                  range === option.value
                    ? "bg-primary text-primary-foreground shadow-sm"
                    : "text-muted-foreground hover:text-foreground"
                )}
              >
                {option.label}
              </button>
            ))}
          </div>
        }
      />

      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 4 }).map((_, index) => (
            <Card key={index}>
              <CardContent className="space-y-3 p-5">
                <Skeleton className="h-4 w-20" />
                <Skeleton className="h-8 w-28" />
                <Skeleton className="h-3 w-24" />
              </CardContent>
            </Card>
          ))}
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {kpis.map((kpi) => (
            <Card key={kpi.label} className="transition-shadow hover:shadow-md">
              <CardContent className="p-5">
                <div className="flex items-start justify-between gap-3">
                  <div className="space-y-2">
                    <p className="text-sm text-muted-foreground">{kpi.label}</p>
                    <p className="text-2xl font-semibold tracking-tight">
                      {kpi.value}
                    </p>
                    <p className="flex items-center gap-1 text-xs text-muted-foreground">
                      <TrendingUp className="size-3 text-emerald-500" />
                      {kpi.hint}
                    </p>
                  </div>
                  <span
                    className={cn(
                      "flex size-10 items-center justify-center rounded-xl",
                      kpi.tone
                    )}
                  >
                    <kpi.icon className="size-5" />
                  </span>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <div className="grid gap-4 xl:grid-cols-[1.6fr_1fr]">
        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <div>
              <CardTitle>检测趋势</CardTitle>
              <p className="mt-1 text-xs text-muted-foreground">
                每日检测总量与伪造数量
              </p>
            </div>
            <div className="flex items-center gap-4 text-xs text-muted-foreground">
              <span className="flex items-center gap-1.5">
                <span className="size-2 rounded-full bg-primary" />
                检测量
              </span>
              <span className="flex items-center gap-1.5">
                <span className="size-2 rounded-full bg-destructive" />
                伪造量
              </span>
            </div>
          </CardHeader>
          <CardContent className="h-[300px] pt-2">
            {loading ? (
              <Skeleton className="size-full rounded-lg" />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={summary.trend} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="4 4" stroke="#e8eaf3" vertical={false} />
                  <XAxis
                    dataKey="date"
                    tickLine={false}
                    axisLine={false}
                    tick={{ fontSize: 12, fill: "#6b7086" }}
                    interval="preserveStartEnd"
                    minTickGap={24}
                  />
                  <YAxis
                    tickLine={false}
                    axisLine={false}
                    tick={{ fontSize: 12, fill: "#6b7086" }}
                  />
                  <Tooltip
                    contentStyle={{
                      borderRadius: 10,
                      border: "1px solid #e5e7f0",
                      boxShadow: "0 8px 24px rgba(20,21,28,0.08)",
                      fontSize: 12,
                    }}
                  />
                  <Line
                    type="monotone"
                    dataKey="total"
                    name="检测量"
                    stroke="#4f46e5"
                    strokeWidth={2.4}
                    dot={false}
                    activeDot={{ r: 4 }}
                  />
                  <Line
                    type="monotone"
                    dataKey="fake"
                    name="伪造量"
                    stroke="#dc2626"
                    strokeWidth={2.4}
                    dot={false}
                    activeDot={{ r: 4 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>结果分布</CardTitle>
            <p className="mt-1 text-xs text-muted-foreground">
              真实与伪造占比
            </p>
          </CardHeader>
          <CardContent className="h-[300px] pt-0">
            {loading ? (
              <Skeleton className="size-full rounded-lg" />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={pieData}
                    dataKey="value"
                    nameKey="name"
                    innerRadius={64}
                    outerRadius={92}
                    paddingAngle={3}
                    strokeWidth={0}
                  >
                    {pieData.map((item) => (
                      <Cell key={item.name} fill={item.color} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{
                      borderRadius: 10,
                      border: "1px solid #e5e7f0",
                      fontSize: 12,
                    }}
                  />
                  <Legend
                    verticalAlign="bottom"
                    iconType="circle"
                    iconSize={8}
                    formatter={(value) => (
                      <span className="text-xs text-muted-foreground">{value}</span>
                    )}
                  />
                </PieChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>算法检测对比</CardTitle>
          <p className="mt-1 text-xs text-muted-foreground">
            按算法统计检测量，用于评估算法使用分布
          </p>
        </CardHeader>
        <CardContent className="h-[220px] pt-0">
          {loading ? (
            <Skeleton className="size-full rounded-lg" />
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={summary.byAlgorithm}
                layout="vertical"
                margin={{ top: 4, right: 24, left: 8, bottom: 4 }}
              >
                <CartesianGrid strokeDasharray="4 4" stroke="#e8eaf3" horizontal={false} />
                <XAxis type="number" hide />
                <YAxis
                  type="category"
                  dataKey="name"
                  width={150}
                  tickLine={false}
                  axisLine={false}
                  tick={{ fontSize: 12, fill: "#4b4f65" }}
                />
                <Tooltip
                  cursor={{ fill: "rgba(79,70,229,0.06)" }}
                  contentStyle={{
                    borderRadius: 10,
                    border: "1px solid #e5e7f0",
                    fontSize: 12,
                  }}
                />
                <Bar dataKey="count" name="检测量" radius={[0, 6, 6, 0]} barSize={26}>
                  {summary.byAlgorithm.map((item, index) => (
                    <Cell
                      key={item.algorithmId}
                      fill={index === 0 ? "#4f46e5" : "#8b5cf6"}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
