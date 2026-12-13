"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Eye, FileText, Link2, Save, Tags } from "lucide-react";
import { toast } from "sonner";

import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { PageHeader } from "@/components/layout/page-header";
import { Markdown } from "@/components/shared/markdown";
import { articleCategories } from "@/mocks/data";
import type { Article } from "@/types/article";

const articleSchema = z.object({
  title: z.string().min(1, "请输入文章标题").max(80, "标题最多 80 字"),
  summary: z.string().min(1, "请输入文章摘要").max(200, "摘要最多 200 字"),
  category: z.string().min(1, "请选择分类"),
  tags: z.string(),
  coverUrl: z.string(),
  status: z.enum(["draft", "published"]),
  content: z.string().min(1, "请输入文章正文"),
});

type ArticleValues = z.infer<typeof articleSchema>;

export function ArticleForm({ article }: { article?: Article }) {
  const router = useRouter();
  const isEdit = !!article;

  const {
    register,
    handleSubmit,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<ArticleValues>({
    resolver: zodResolver(articleSchema),
    defaultValues: {
      title: article?.title ?? "",
      summary: article?.summary ?? "",
      category: article?.category ?? articleCategories[0],
      tags: article?.tags.join(", ") ?? "",
      coverUrl: article?.coverUrl ?? "",
      status: article?.status ?? "draft",
      content: article?.content ?? "",
    },
  });

  const content = watch("content");
  const title = watch("title");

  const onSubmit = async (values: ArticleValues) => {
    await new Promise((resolve) => setTimeout(resolve, 500));
    toast.success(isEdit ? "文章已更新" : "文章已创建", {
      description: `《${values.title}》已保存为${values.status === "published" ? "已发布" : "草稿"}状态。`,
    });
    router.push("/admin/knowledge");
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-5">
      <PageHeader
        title={isEdit ? "编辑文章" : "新建文章"}
        description="撰写 Markdown 正文，实时预览渲染效果。"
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
                <BreadcrumbPage>{isEdit ? "编辑文章" : "新建文章"}</BreadcrumbPage>
              </BreadcrumbItem>
            </BreadcrumbList>
          </Breadcrumb>
        }
        actions={
          <>
            <Button asChild variant="outline" type="button">
              <Link href="/admin/knowledge">取消</Link>
            </Button>
            <Button type="submit" className="gap-1.5" disabled={isSubmitting}>
              <Save className="size-4" />
              {isSubmitting ? "保存中..." : "保存文章"}
            </Button>
          </>
        }
      />

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-sm">
            <FileText className="size-4 text-muted-foreground" />
            基本信息
          </CardTitle>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="title">
              标题 <span className="text-destructive">*</span>
            </Label>
            <Input
              id="title"
              placeholder="请输入文章标题"
              aria-invalid={!!errors.title}
              {...register("title")}
            />
            {errors.title && (
              <p className="text-xs text-destructive">{errors.title.message}</p>
            )}
          </div>

          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="summary">
              摘要 <span className="text-destructive">*</span>
            </Label>
            <Textarea
              id="summary"
              rows={3}
              placeholder="简要描述文章内容，用于列表展示"
              aria-invalid={!!errors.summary}
              {...register("summary")}
            />
            {errors.summary && (
              <p className="text-xs text-destructive">{errors.summary.message}</p>
            )}
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="category">分类</Label>
            <Select id="category" {...register("category")}>
              {articleCategories.map((category) => (
                <option key={category} value={category}>
                  {category}
                </option>
              ))}
            </Select>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="status">状态</Label>
            <Select id="status" {...register("status")}>
              <option value="draft">草稿</option>
              <option value="published">已发布</option>
            </Select>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="tags" className="flex items-center gap-1.5">
              <Tags className="size-3.5 text-muted-foreground" />
              标签
            </Label>
            <Input
              id="tags"
              placeholder="使用英文逗号分隔，如：换脸, 图像检测"
              {...register("tags")}
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="coverUrl" className="flex items-center gap-1.5">
              <Link2 className="size-3.5 text-muted-foreground" />
              封面地址
            </Label>
            <Input
              id="coverUrl"
              placeholder="https://example.com/cover.png"
              {...register("coverUrl")}
            />
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex-row items-center justify-between">
          <CardTitle className="flex items-center gap-2 text-sm">
            <FileText className="size-4 text-muted-foreground" />
            正文内容
          </CardTitle>
          <span className="text-xs text-muted-foreground">
            Markdown · {content.length} 字符
          </span>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 lg:grid-cols-2">
            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <Label htmlFor="content">Markdown 编辑</Label>
                <span className="text-xs text-muted-foreground">支持标题、列表、代码块、表格</span>
              </div>
              <Textarea
                id="content"
                rows={22}
                placeholder={"# 标题\n\n在这里撰写正文内容..."}
                className="min-h-[420px] font-mono text-[13px] leading-6"
                aria-invalid={!!errors.content}
                {...register("content")}
              />
              {errors.content && (
                <p className="text-xs text-destructive">{errors.content.message}</p>
              )}
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                <Eye className="size-3.5" />
                实时预览
              </div>
              <div className="thin-scrollbar h-[420px] overflow-y-auto rounded-lg border border-border bg-card p-4">
                {content ? (
                  <Markdown content={content} />
                ) : (
                  <div className="flex h-full flex-col items-center justify-center gap-2 text-center text-sm text-muted-foreground">
                    <FileText className="size-8 opacity-40" />
                    <p>输入正文后在此预览</p>
                    {title && (
                      <p className="text-xs">
                        当前标题：<span className="font-medium">{title}</span>
                      </p>
                    )}
                  </div>
                )}
              </div>
            </div>
          </div>
        </CardContent>
      </Card>
    </form>
  );
}
