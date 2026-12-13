"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  ArrowLeft,
  Gauge,
  ImageIcon,
  Save,
  Settings2,
  Video,
} from "lucide-react";
import { toast } from "sonner";

import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Alert, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Slider } from "@/components/ui/slider";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { PageHeader } from "@/components/layout/page-header";
import { formatDateTime } from "@/lib/utils";
import type { Algorithm } from "@/types/algorithm";

export function AlgorithmConfigView({ algorithm }: { algorithm: Algorithm }) {
  const router = useRouter();
  const [enabled, setEnabled] = useState(algorithm.enabled);
  const [threshold, setThreshold] = useState(algorithm.threshold);
  const [version, setVersion] = useState(algorithm.version);
  const [description, setDescription] = useState(algorithm.description);
  const [confirmOpen, setConfirmOpen] = useState(false);

  const dirty =
    enabled !== algorithm.enabled ||
    threshold !== algorithm.threshold ||
    version !== algorithm.version ||
    description !== algorithm.description;

  const handleSave = () => {
    toast.success("算法配置已保存", {
      description: `${algorithm.name} 已更新为 ${version}，阈值 ${threshold.toFixed(2)}。`,
    });
    router.push("/admin/knowledge?tab=algorithms");
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title={`配置 · ${algorithm.name}`}
        description="调整算法的启用状态、判定阈值与版本信息。"
        breadcrumb={
          <Breadcrumb>
            <BreadcrumbList>
              <BreadcrumbItem>
                <Link href="/admin/knowledge" className="hover:text-foreground">
                  知识文章
                </Link>
              </BreadcrumbItem>
              <BreadcrumbSeparator />
              <BreadcrumbItem>
                <Link
                  href="/admin/knowledge?tab=algorithms"
                  className="hover:text-foreground"
                >
                  检测算法
                </Link>
              </BreadcrumbItem>
              <BreadcrumbSeparator />
              <BreadcrumbItem>
                <BreadcrumbPage>配置</BreadcrumbPage>
              </BreadcrumbItem>
            </BreadcrumbList>
          </Breadcrumb>
        }
        actions={
          <>
            <Button asChild variant="outline" className="gap-1.5">
              <Link href="/admin/knowledge?tab=algorithms">
                <ArrowLeft className="size-4" />
                返回
              </Link>
            </Button>
            <Button
              className="gap-1.5"
              disabled={!dirty}
              onClick={() => setConfirmOpen(true)}
            >
              <Save className="size-4" />
              保存配置
            </Button>
          </>
        }
      />

      <Alert variant="destructive">
        <AlertTitle>修改将影响线上检测</AlertTitle>
        <div className="text-sm text-muted-foreground">
          阈值与版本变更会立即作用于后续检测任务，请在保存前确认影响范围。
        </div>
      </Alert>

      <div className="grid gap-5 lg:grid-cols-[1.3fr_1fr]">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <Settings2 className="size-4 text-muted-foreground" />
              运行配置
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-6">
            <div className="flex items-center justify-between rounded-lg border border-border bg-muted/30 px-4 py-3">
              <div>
                <p className="text-sm font-medium">启用检测算法</p>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  停用后该算法将不再接收新的检测任务
                </p>
              </div>
              <Switch
                checked={enabled}
                onCheckedChange={setEnabled}
                aria-label="启用检测算法"
              />
            </div>

            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <Label className="flex items-center gap-1.5">
                  <Gauge className="size-3.5 text-muted-foreground" />
                  判定阈值
                </Label>
                <span className="rounded-md bg-primary/10 px-2 py-0.5 font-mono text-sm font-semibold text-primary">
                  {threshold.toFixed(2)}
                </span>
              </div>
              <Slider
                value={[threshold]}
                min={0}
                max={1}
                step={0.01}
                onValueChange={(values) => setThreshold(values[0] ?? threshold)}
                disabled={!enabled}
              />
              <div className="flex justify-between text-xs text-muted-foreground">
                <span>0.00 · 更宽松</span>
                <span>1.00 · 更严格</span>
              </div>
              <p className="text-xs leading-relaxed text-muted-foreground">
                阈值越高，判定为伪造的门槛越高，误报更少但可能增加漏报。
              </p>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="description">算法描述</Label>
              <Textarea
                id="description"
                rows={4}
                value={description}
                onChange={(event) => setDescription(event.target.value)}
              />
            </div>
          </CardContent>
        </Card>

        <div className="space-y-5">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-sm">
                {algorithm.mediaType === "image" ? (
                  <ImageIcon className="size-4 text-muted-foreground" />
                ) : (
                  <Video className="size-4 text-muted-foreground" />
                )}
                基础信息
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="algorithmName">算法名称</Label>
                <Input id="algorithmName" value={algorithm.name} disabled />
              </div>
              <div className="space-y-1.5">
                <Label>适用媒体</Label>
                <div>
                  <Badge variant="outline">
                    {algorithm.mediaType === "image" ? "图像" : "视频"}
                  </Badge>
                </div>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="version">版本号</Label>
                <Input
                  id="version"
                  value={version}
                  onChange={(event) => setVersion(event.target.value)}
                  placeholder="如 v2.4.1"
                />
              </div>
              <div className="space-y-1.5">
                <Label>最近更新</Label>
                <p className="text-sm text-muted-foreground">
                  {formatDateTime(algorithm.updatedAt)}
                </p>
              </div>
            </CardContent>
          </Card>

          <Card className="bg-muted/40">
            <CardContent className="space-y-2 p-4 text-xs leading-relaxed text-muted-foreground">
              <p className="flex items-center gap-1.5 font-medium text-foreground">
                <AlertTriangle className="size-3.5 text-amber-500" />
                操作提示
              </p>
              <p>· 阈值调整建议小步变更，并观察一段时间的误报率。</p>
              <p>· 版本号应当与后端实际部署的模型保持一致。</p>
              <p>· 所有配置变更都会被记录在审计日志中。</p>
            </CardContent>
          </Card>
        </div>
      </div>

      <AlertDialog open={confirmOpen} onOpenChange={setConfirmOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>确认保存算法配置？</AlertDialogTitle>
            <AlertDialogDescription>
              本次修改：{enabled ? "启用" : "停用"}算法，阈值{" "}
              {threshold.toFixed(2)}，版本 {version}。变更将影响后续所有检测任务。
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>取消</AlertDialogCancel>
            <AlertDialogAction onClick={handleSave}>确认保存</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
