/* eslint-disable @next/next/no-img-element */

import Link from "next/link";
import { ArrowLeft, Clock3, Cpu, FileImage, Play, ScanSearch } from "lucide-react";

import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Separator } from "@/components/ui/separator";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/shared/empty-state";
import { mockAlgorithms, mockDetections } from "@/mocks/data";
import { formatDateTime, formatPercent } from "@/lib/utils";

export default async function DetectionDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const record = mockDetections.find((item) => item.id === id);

  if (!record) {
    return (
      <div className="space-y-5">
        <PageHeader title="检测详情" description="查看单条检测记录的完整信息。" />
        <Card>
          <CardContent>
            <EmptyState
              icon={ScanSearch}
              title="检测记录不存在"
              description="该记录可能已被删除，或链接地址有误。"
              action={
                <Button asChild variant="outline" size="sm">
                  <Link href="/admin/records">返回检测记录</Link>
                </Button>
              }
            />
          </CardContent>
        </Card>
      </div>
    );
  }

  const algorithm = mockAlgorithms.find((item) => item.id === record.algorithmId);
  const isFake = record.result === "fake";
  const fileSize = record.mediaType === "image" ? "1.24 MB" : "18.6 MB";

  return (
    <div className="space-y-5">
      <PageHeader
        title={record.fileName}
        description={`检测记录 ${record.id}`}
        breadcrumb={
          <Breadcrumb>
            <BreadcrumbList>
              <BreadcrumbItem>
                <Link href="/admin/records" className="hover:text-foreground">
                  检测记录
                </Link>
              </BreadcrumbItem>
              <BreadcrumbSeparator />
              <BreadcrumbItem>
                <BreadcrumbPage>详情</BreadcrumbPage>
              </BreadcrumbItem>
            </BreadcrumbList>
          </Breadcrumb>
        }
        actions={
          <Button asChild variant="outline" className="gap-1.5">
            <Link href="/admin/records">
              <ArrowLeft className="size-4" />
              返回列表
            </Link>
          </Button>
        }
      />

      <div className="grid gap-5 lg:grid-cols-[1.5fr_1fr]">
        <div className="space-y-5">
          <Card className="overflow-hidden">
            <div className="relative flex aspect-video items-center justify-center bg-slate-900">
              {record.mediaType === "image" ? (
                <img
                  src={record.mediaUrl}
                  alt={record.fileName}
                  className="size-full object-cover"
                />
              ) : (
                <>
                  <img
                    src={record.thumbnailUrl}
                    alt={`${record.fileName} 视频预览`}
                    className="size-full object-cover opacity-80"
                  />
                  <span className="absolute flex size-14 items-center justify-center rounded-full bg-white/90 text-slate-900 shadow-lg backdrop-blur">
                    <Play className="ml-0.5 size-6 fill-current" />
                  </span>
                  <span className="absolute bottom-3 left-3 rounded-md bg-black/50 px-2 py-0.5 text-xs text-white">
                    视频预览
                  </span>
                </>
              )}
            </div>
            <CardContent className="grid gap-4 p-5 sm:grid-cols-3">
              <div>
                <p className="text-xs text-muted-foreground">文件名</p>
                <p className="mt-1 truncate text-sm font-medium">{record.fileName}</p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">媒体类型</p>
                <p className="mt-1 text-sm font-medium">
                  {record.mediaType === "image" ? "图像" : "视频"}
                </p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">文件大小</p>
                <p className="mt-1 text-sm font-medium">{fileSize}</p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-sm">
                <FileImage className="size-4 text-muted-foreground" />
                原始文件信息
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 pt-0">
              {[
                { label: "记录 ID", value: record.id },
                { label: "上传 / 检测时间", value: formatDateTime(record.createdAt) },
                {
                  label: "检测模型",
                  value: `${algorithm?.name ?? record.algorithmName} · ${algorithm?.version ?? "v1.0.0"}`,
                },
              ].map((row) => (
                <div
                  key={row.label}
                  className="flex flex-col gap-1 text-sm sm:flex-row sm:items-center sm:justify-between"
                >
                  <span className="text-muted-foreground">{row.label}</span>
                  <span className="font-medium break-all">{row.value}</span>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>

        <div className="space-y-5">
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-sm">检测结论</CardTitle>
            </CardHeader>
            <CardContent className="space-y-5 pt-0">
              <div
                className={
                  isFake
                    ? "rounded-xl border border-destructive/20 bg-destructive/5 p-4"
                    : "rounded-xl border border-success/20 bg-success/5 p-4"
                }
              >
                <div className="flex items-center justify-between">
                  <span className="text-sm text-muted-foreground">判定结果</span>
                  <Badge variant={isFake ? "destructive" : "success"}>
                    {isFake ? "伪造" : "真实"}
                  </Badge>
                </div>
                <p
                  className={
                    isFake
                      ? "mt-3 text-3xl font-semibold tracking-tight text-destructive"
                      : "mt-3 text-3xl font-semibold tracking-tight text-success"
                  }
                >
                  {formatPercent(record.confidence)}
                </p>
                <p className="mt-1 text-xs text-muted-foreground">
                  模型判定为{isFake ? "伪造" : "真实"}的置信度
                </p>
                <div className="mt-3">
                  <Progress
                    value={record.confidence * 100}
                    indicatorClassName={isFake ? "bg-destructive" : "bg-success"}
                  />
                </div>
              </div>

              <Separator />

              <div className="space-y-3">
                {[
                  {
                    icon: Cpu,
                    label: "使用算法",
                    value: algorithm?.name ?? record.algorithmName,
                  },
                  { icon: FileImage, label: "算法版本", value: algorithm?.version ?? "v1.0.0" },
                  {
                    icon: Clock3,
                    label: "检测耗时",
                    value: `${(record.costMs / 1000).toFixed(2)} 秒`,
                  },
                  {
                    icon: ScanSearch,
                    label: "判定阈值",
                    value: algorithm ? algorithm.threshold.toFixed(2) : "0.60",
                  },
                ].map((item) => (
                  <div key={item.label} className="flex items-center justify-between gap-3">
                    <span className="flex items-center gap-2 text-sm text-muted-foreground">
                      <item.icon className="size-3.5" />
                      {item.label}
                    </span>
                    <span className="text-sm font-medium">{item.value}</span>
                  </div>
                ))}
              </div>

              <Button asChild className="w-full">
                <Link href="/user/chat">就检测结论继续提问</Link>
              </Button>
            </CardContent>
          </Card>

          <Card className="bg-muted/40">
            <CardContent className="p-4 text-xs leading-relaxed text-muted-foreground">
              检测结果由模型自动生成，仅作为辅助判断依据。对于高风险场景，建议结合人工复核与原始素材进行确认。
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
