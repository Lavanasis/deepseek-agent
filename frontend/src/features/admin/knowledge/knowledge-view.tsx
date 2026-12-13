"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  BookOpen,
  FilePenLine,
  FileText,
  ImageIcon,
  Plus,
  Search,
  Trash2,
  Video,
} from "lucide-react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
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
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/shared/empty-state";
import { mockAlgorithms, mockArticles } from "@/mocks/data";
import { formatDateTime } from "@/lib/utils";
import type { Article } from "@/types/article";
import type { Algorithm } from "@/types/algorithm";

type TabValue = "articles" | "algorithms";

export function KnowledgeView({ initialTab = "articles" }: { initialTab?: TabValue }) {
  const router = useRouter();
  const [tab, setTab] = useState<TabValue>(initialTab);
  const [articles, setArticles] = useState<Article[]>(mockArticles);
  const [algorithms, setAlgorithms] = useState<Algorithm[]>(mockAlgorithms);
  const [keyword, setKeyword] = useState("");
  const [status, setStatus] = useState<"all" | "draft" | "published">("all");
  const [deleteTarget, setDeleteTarget] = useState<Article | null>(null);

  const filteredArticles = useMemo(() => {
    return articles.filter((article) => {
      if (
        keyword &&
        !article.title.toLowerCase().includes(keyword.toLowerCase())
      ) {
        return false;
      }
      if (status !== "all" && article.status !== status) return false;
      return true;
    });
  }, [articles, keyword, status]);

  const handleTabChange = (value: string) => {
    const next = value as TabValue;
    setTab(next);
    router.replace(
      next === "articles" ? "/admin/knowledge" : `/admin/knowledge?tab=${next}`,
      { scroll: false }
    );
  };

  const togglePublish = (article: Article) => {
    const nextStatus = article.status === "published" ? "draft" : "published";
    setArticles((prev) =>
      prev.map((item) =>
        item.id === article.id
          ? { ...item, status: nextStatus, updatedAt: new Date().toISOString() }
          : item
      )
    );
    toast.success(nextStatus === "published" ? "文章已发布" : "文章已下线");
  };

  const handleDelete = () => {
    if (!deleteTarget) return;
    setArticles((prev) => prev.filter((item) => item.id !== deleteTarget.id));
    toast.success("文章已删除");
    setDeleteTarget(null);
  };

  const toggleAlgorithm = (algorithm: Algorithm, enabled: boolean) => {
    setAlgorithms((prev) =>
      prev.map((item) =>
        item.id === algorithm.id
          ? { ...item, enabled, updatedAt: new Date().toISOString() }
          : item
      )
    );
    toast.success(`${algorithm.name} 已${enabled ? "启用" : "停用"}`);
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="知识文章"
        description="管理知识文章内容，并查看平台内置的检测算法配置。"
      />

      <Tabs value={tab} onValueChange={handleTabChange}>
        <TabsList>
          <TabsTrigger value="articles" className="gap-1.5">
            <FileText className="size-3.5" />
            知识文章
            <Badge variant="secondary" className="ml-0.5 px-1.5 py-0 text-[10px]">
              {articles.length}
            </Badge>
          </TabsTrigger>
          <TabsTrigger value="algorithms" className="gap-1.5">
            <BookOpen className="size-3.5" />
            检测算法
            <Badge variant="secondary" className="ml-0.5 px-1.5 py-0 text-[10px]">
              {algorithms.length}
            </Badge>
          </TabsTrigger>
        </TabsList>

        <TabsContent value="articles" className="space-y-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-1 flex-col gap-2 sm:flex-row sm:items-center">
              <div className="relative sm:max-w-xs">
                <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  placeholder="搜索文章标题"
                  className="pl-9"
                  value={keyword}
                  onChange={(event) => setKeyword(event.target.value)}
                />
              </div>
              <Select
                className="sm:w-36"
                value={status}
                onChange={(event) =>
                  setStatus(event.target.value as typeof status)
                }
              >
                <option value="all">全部状态</option>
                <option value="published">已发布</option>
                <option value="draft">草稿</option>
              </Select>
            </div>
            <Button asChild className="gap-1.5">
              <Link href="/admin/knowledge/articles/new">
                <Plus className="size-4" />
                新建文章
              </Link>
            </Button>
          </div>

          <Card>
            <CardContent className="p-0">
              {filteredArticles.length === 0 ? (
                <EmptyState
                  icon={FileText}
                  title="没有符合条件的文章"
                  description="调整搜索关键词或状态筛选后再试。"
                  action={
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => {
                        setKeyword("");
                        setStatus("all");
                      }}
                    >
                      重置筛选
                    </Button>
                  }
                />
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow className="hover:bg-transparent">
                      <TableHead>标题</TableHead>
                      <TableHead className="hidden md:table-cell">分类</TableHead>
                      <TableHead>状态</TableHead>
                      <TableHead className="hidden lg:table-cell">更新时间</TableHead>
                      <TableHead className="text-right">操作</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {filteredArticles.map((article) => (
                      <TableRow key={article.id}>
                        <TableCell className="max-w-[320px]">
                          <p className="truncate text-sm font-medium">
                            {article.title}
                          </p>
                          <p className="mt-0.5 hidden truncate text-xs text-muted-foreground sm:block">
                            {article.summary}
                          </p>
                        </TableCell>
                        <TableCell className="hidden md:table-cell">
                          <Badge variant="outline">{article.category}</Badge>
                        </TableCell>
                        <TableCell>
                          <Badge
                            variant={
                              article.status === "published" ? "success" : "warning"
                            }
                          >
                            {article.status === "published" ? "已发布" : "草稿"}
                          </Badge>
                        </TableCell>
                        <TableCell className="hidden text-sm text-muted-foreground lg:table-cell">
                          {formatDateTime(article.updatedAt)}
                        </TableCell>
                        <TableCell>
                          <div className="flex items-center justify-end gap-1">
                            <Button
                              asChild
                              variant="ghost"
                              size="sm"
                              className="gap-1"
                            >
                              <Link
                                href={`/admin/knowledge/articles/${article.id}/edit`}
                              >
                                <FilePenLine className="size-3.5" />
                                编辑
                              </Link>
                            </Button>
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => togglePublish(article)}
                            >
                              {article.status === "published" ? "下线" : "发布"}
                            </Button>
                            <Button
                              variant="ghost"
                              size="icon-sm"
                              className="text-muted-foreground hover:text-destructive"
                              onClick={() => setDeleteTarget(article)}
                              aria-label={`删除 ${article.title}`}
                            >
                              <Trash2 className="size-4" />
                            </Button>
                          </div>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="algorithms">
          <div className="grid gap-4 md:grid-cols-2">
            {algorithms.map((algorithm) => (
              <Card key={algorithm.id} className="flex flex-col">
                <CardContent className="flex flex-1 flex-col gap-4 p-5">
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-center gap-3">
                      <span
                        className={
                          algorithm.mediaType === "image"
                            ? "flex size-11 items-center justify-center rounded-xl bg-primary/10 text-primary"
                            : "flex size-11 items-center justify-center rounded-xl bg-sky-100 text-sky-600"
                        }
                      >
                        {algorithm.mediaType === "image" ? (
                          <ImageIcon className="size-5" />
                        ) : (
                          <Video className="size-5" />
                        )}
                      </span>
                      <div>
                        <p className="text-sm font-semibold">{algorithm.name}</p>
                        <p className="mt-0.5 text-xs text-muted-foreground">
                          {algorithm.mediaType === "image" ? "图像" : "视频"} ·{" "}
                          {algorithm.version}
                        </p>
                      </div>
                    </div>
                    <Switch
                      checked={algorithm.enabled}
                      onCheckedChange={(checked) =>
                        toggleAlgorithm(algorithm, checked)
                      }
                      aria-label={`${algorithm.name} 启用开关`}
                    />
                  </div>

                  <p className="flex-1 text-sm leading-relaxed text-muted-foreground">
                    {algorithm.description}
                  </p>

                  <div className="flex items-center justify-between rounded-lg bg-muted/60 px-3 py-2 text-xs">
                    <span className="text-muted-foreground">
                      判定阈值
                      <span className="ml-1.5 font-medium text-foreground">
                        {algorithm.threshold.toFixed(2)}
                      </span>
                    </span>
                    <span
                      className={
                        algorithm.enabled
                          ? "flex items-center gap-1.5 font-medium text-success"
                          : "flex items-center gap-1.5 font-medium text-muted-foreground"
                      }
                    >
                      <span
                        className={
                          algorithm.enabled
                            ? "size-1.5 rounded-full bg-success"
                            : "size-1.5 rounded-full bg-muted-foreground"
                        }
                      />
                      {algorithm.enabled ? "已启用" : "已停用"}
                    </span>
                  </div>

                  <Button asChild variant="outline" className="w-full">
                    <Link href={`/admin/knowledge/algorithms/${algorithm.id}`}>
                      配置算法
                    </Link>
                  </Button>
                </CardContent>
              </Card>
            ))}
          </div>
        </TabsContent>
      </Tabs>

      <AlertDialog
        open={!!deleteTarget}
        onOpenChange={(open) => {
          if (!open) setDeleteTarget(null);
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>确认删除这篇文章？</AlertDialogTitle>
            <AlertDialogDescription>
              删除后不可恢复，文章「{deleteTarget?.title}」将从知识库中移除。
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>取消</AlertDialogCancel>
            <AlertDialogAction onClick={handleDelete}>确认删除</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
