"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  ChevronLeft,
  ChevronRight,
  FileImage,
  FileVideo,
  RotateCcw,
  ScanSearch,
  Search,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/shared/empty-state";
import { TableSkeleton } from "@/components/shared/loading-state";
import { mockAlgorithms, mockDetections } from "@/mocks/data";
import { cn, formatDateTime, formatPercent } from "@/lib/utils";

const PAGE_SIZES = [10, 20, 50];

const initialFilters = {
  keyword: "",
  mediaType: "all" as "all" | "image" | "video",
  result: "all" as "all" | "real" | "fake",
  algorithmId: "all",
  dateFrom: "",
  dateTo: "",
};

export function RecordsView() {
  const [filters, setFilters] = useState(initialFilters);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const timer = window.setTimeout(() => setLoading(false), 320);
    return () => window.clearTimeout(timer);
  }, []);

  const updateFilter = <K extends keyof typeof initialFilters>(
    key: K,
    value: (typeof initialFilters)[K]
  ) => {
    setFilters((prev) => ({ ...prev, [key]: value }));
    setPage(1);
  };

  const filtered = useMemo(() => {
    return mockDetections.filter((record) => {
      if (
        filters.keyword &&
        !record.fileName.toLowerCase().includes(filters.keyword.toLowerCase())
      ) {
        return false;
      }
      if (filters.mediaType !== "all" && record.mediaType !== filters.mediaType) {
        return false;
      }
      if (filters.result !== "all" && record.result !== filters.result) {
        return false;
      }
      if (
        filters.algorithmId !== "all" &&
        record.algorithmId !== filters.algorithmId
      ) {
        return false;
      }
      if (filters.dateFrom && record.createdAt.slice(0, 10) < filters.dateFrom) {
        return false;
      }
      if (filters.dateTo && record.createdAt.slice(0, 10) > filters.dateTo) {
        return false;
      }
      return true;
    });
  }, [filters]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const currentPage = Math.min(page, totalPages);
  const paged = filtered.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  );

  const resetFilters = () => {
    setFilters(initialFilters);
    setPage(1);
  };

  const hasActiveFilter =
    filters.keyword ||
    filters.mediaType !== "all" ||
    filters.result !== "all" ||
    filters.algorithmId !== "all" ||
    filters.dateFrom ||
    filters.dateTo;

  return (
    <div className="space-y-5">
      <PageHeader
        title="检测记录"
        description="查看所有图像与视频的检测结果，支持按条件筛选与分页。"
      />

      <Card>
        <CardContent className="p-4 sm:p-5">
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <div className="space-y-1.5 sm:col-span-2 xl:col-span-1">
              <Label htmlFor="keyword" className="text-xs text-muted-foreground">
                文件名
              </Label>
              <div className="relative">
                <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  id="keyword"
                  placeholder="搜索文件名"
                  className="pl-9"
                  value={filters.keyword}
                  onChange={(event) => updateFilter("keyword", event.target.value)}
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="mediaType" className="text-xs text-muted-foreground">
                媒体类型
              </Label>
              <Select
                id="mediaType"
                value={filters.mediaType}
                onChange={(event) =>
                  updateFilter("mediaType", event.target.value as typeof filters.mediaType)
                }
              >
                <option value="all">全部类型</option>
                <option value="image">图像</option>
                <option value="video">视频</option>
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="result" className="text-xs text-muted-foreground">
                检测结果
              </Label>
              <Select
                id="result"
                value={filters.result}
                onChange={(event) =>
                  updateFilter("result", event.target.value as typeof filters.result)
                }
              >
                <option value="all">全部结果</option>
                <option value="real">真实</option>
                <option value="fake">伪造</option>
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="algorithm" className="text-xs text-muted-foreground">
                检测算法
              </Label>
              <Select
                id="algorithm"
                value={filters.algorithmId}
                onChange={(event) => updateFilter("algorithmId", event.target.value)}
              >
                <option value="all">全部算法</option>
                {mockAlgorithms.map((algorithm) => (
                  <option key={algorithm.id} value={algorithm.id}>
                    {algorithm.name}
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="dateFrom" className="text-xs text-muted-foreground">
                开始日期
              </Label>
              <Input
                id="dateFrom"
                type="date"
                value={filters.dateFrom}
                onChange={(event) => updateFilter("dateFrom", event.target.value)}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="dateTo" className="text-xs text-muted-foreground">
                结束日期
              </Label>
              <Input
                id="dateTo"
                type="date"
                value={filters.dateTo}
                onChange={(event) => updateFilter("dateTo", event.target.value)}
              />
            </div>

            <div className="flex items-end sm:col-span-2 xl:col-span-2">
              <Button
                variant="outline"
                className="w-full gap-2 sm:w-auto"
                onClick={resetFilters}
                disabled={!hasActiveFilter}
              >
                <RotateCcw className="size-4" />
                重置筛选
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardContent className="p-0">
          {loading ? (
            <div className="p-2">
              <TableSkeleton />
            </div>
          ) : paged.length === 0 ? (
            <EmptyState
              icon={ScanSearch}
              title="没有符合条件的检测记录"
              description="尝试调整筛选条件，或重置后重新查看。"
              action={
                <Button variant="outline" size="sm" onClick={resetFilters}>
                  重置筛选
                </Button>
              }
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow className="hover:bg-transparent">
                  <TableHead>文件名</TableHead>
                  <TableHead>媒体类型</TableHead>
                  <TableHead className="hidden md:table-cell">算法</TableHead>
                  <TableHead>结果</TableHead>
                  <TableHead className="hidden sm:table-cell">置信度</TableHead>
                  <TableHead className="hidden lg:table-cell">检测时间</TableHead>
                  <TableHead className="text-right">操作</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {paged.map((record) => (
                  <TableRow key={record.id}>
                    <TableCell>
                      <div className="flex items-center gap-2.5">
                        <span
                          className={cn(
                            "flex size-8 shrink-0 items-center justify-center rounded-lg",
                            record.mediaType === "image"
                              ? "bg-primary/10 text-primary"
                              : "bg-sky-100 text-sky-600"
                          )}
                        >
                          {record.mediaType === "image" ? (
                            <FileImage className="size-4" />
                          ) : (
                            <FileVideo className="size-4" />
                          )}
                        </span>
                        <span className="max-w-[180px] truncate text-sm font-medium">
                          {record.fileName}
                        </span>
                      </div>
                    </TableCell>
                    <TableCell>
                      <Badge variant="outline">
                        {record.mediaType === "image" ? "图像" : "视频"}
                      </Badge>
                    </TableCell>
                    <TableCell className="hidden max-w-[160px] truncate text-sm text-muted-foreground md:table-cell">
                      {record.algorithmName}
                    </TableCell>
                    <TableCell>
                      <Badge
                        variant={record.result === "fake" ? "destructive" : "success"}
                      >
                        {record.result === "fake" ? "伪造" : "真实"}
                      </Badge>
                    </TableCell>
                    <TableCell className="hidden sm:table-cell">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-medium">
                          {formatPercent(record.confidence)}
                        </span>
                        <span className="hidden h-1.5 w-14 overflow-hidden rounded-full bg-secondary lg:block">
                          <span
                            className={cn(
                              "block h-full rounded-full",
                              record.result === "fake"
                                ? "bg-destructive"
                                : "bg-success"
                            )}
                            style={{ width: `${record.confidence * 100}%` }}
                          />
                        </span>
                      </div>
                    </TableCell>
                    <TableCell className="hidden text-sm text-muted-foreground lg:table-cell">
                      {formatDateTime(record.createdAt)}
                    </TableCell>
                    <TableCell className="text-right">
                      <Button asChild variant="ghost" size="sm" className="gap-1">
                        <Link href={`/admin/records/${record.id}`}>
                          查看
                          <ChevronRight className="size-3.5" />
                        </Link>
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}

          {!loading && paged.length > 0 && (
            <div className="flex flex-col gap-3 border-t border-border/70 px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-center gap-2 text-xs text-muted-foreground">
                <span>
                  共 {filtered.length} 条 · 第 {currentPage} / {totalPages} 页
                </span>
                <span className="hidden sm:inline">·</span>
                <label className="hidden items-center gap-1.5 sm:flex">
                  每页
                  <Select
                    className="h-7 w-[72px] text-xs"
                    value={pageSize}
                    onChange={(event) => {
                      setPageSize(Number(event.target.value));
                      setPage(1);
                    }}
                  >
                    {PAGE_SIZES.map((size) => (
                      <option key={size} value={size}>
                        {size}
                      </option>
                    ))}
                  </Select>
                  条
                </label>
              </div>
              <div className="flex items-center gap-1.5">
                <Button
                  variant="outline"
                  size="icon-sm"
                  onClick={() => setPage((value) => Math.max(1, value - 1))}
                  disabled={currentPage <= 1}
                  aria-label="上一页"
                >
                  <ChevronLeft className="size-4" />
                </Button>
                {Array.from({ length: totalPages }).map((_, index) => {
                  const pageNumber = index + 1;
                  if (totalPages > 7) {
                    const isEdge =
                      pageNumber === 1 || pageNumber === totalPages;
                    const isNear = Math.abs(pageNumber - currentPage) <= 1;
                    if (!isEdge && !isNear) {
                      if (pageNumber === 2 || pageNumber === totalPages - 1) {
                        return (
                          <span
                            key={pageNumber}
                            className="px-1 text-xs text-muted-foreground"
                          >
                            …
                          </span>
                        );
                      }
                      return null;
                    }
                  }
                  return (
                    <Button
                      key={pageNumber}
                      variant={pageNumber === currentPage ? "default" : "outline"}
                      size="icon-sm"
                      onClick={() => setPage(pageNumber)}
                    >
                      {pageNumber}
                    </Button>
                  );
                })}
                <Button
                  variant="outline"
                  size="icon-sm"
                  onClick={() => setPage((value) => Math.min(totalPages, value + 1))}
                  disabled={currentPage >= totalPages}
                  aria-label="下一页"
                >
                  <ChevronRight className="size-4" />
                </Button>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
