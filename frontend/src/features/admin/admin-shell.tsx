"use client";

import { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BookOpen,
  ChartColumn,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  ScanSearch,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { cn } from "@/lib/utils";

const menuItems = [
  { label: "数据分析", href: "/admin/analytics", icon: ChartColumn },
  { label: "检测记录", href: "/admin/records", icon: ScanSearch },
  { label: "知识文章", href: "/admin/knowledge", icon: BookOpen },
];

function SidebarNav({
  collapsed = false,
  onNavigate,
}: {
  collapsed?: boolean;
  onNavigate?: () => void;
}) {
  const pathname = usePathname();

  return (
    <nav className="flex flex-col gap-1.5">
      {menuItems.map((item) => {
        const active =
          pathname === item.href || pathname.startsWith(`${item.href}/`);
        return (
          <Link
            key={item.href}
            href={item.href}
            onClick={onNavigate}
            title={collapsed ? item.label : undefined}
            className={cn(
              "group flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
              active
                ? "bg-sidebar-accent text-sidebar-accent-foreground"
                : "text-sidebar-foreground hover:bg-muted hover:text-foreground",
              collapsed && "justify-center px-0"
            )}
          >
            <item.icon
              className={cn("size-4 shrink-0", active && "text-primary")}
            />
            {!collapsed && <span>{item.label}</span>}
          </Link>
        );
      })}
    </nav>
  );
}

export function AdminShell({ children }: { children: React.ReactNode }) {
  const [collapsed, setCollapsed] = useState(false);
  const pathname = usePathname();
  const current = menuItems.find(
    (item) => pathname === item.href || pathname.startsWith(`${item.href}/`)
  );

  return (
    <div className="flex h-[calc(100vh-4rem)] overflow-hidden">
      <aside
        className={cn(
          "hidden shrink-0 flex-col border-r border-sidebar-border bg-sidebar transition-[width] duration-200 lg:flex",
          collapsed ? "w-[76px]" : "w-60"
        )}
      >
        <div
          className={cn(
            "flex h-16 items-center border-b border-sidebar-border px-4",
            collapsed ? "justify-center px-0" : "justify-between"
          )}
        >
          {!collapsed && (
            <span className="text-xs font-semibold tracking-widest text-muted-foreground">
              管理端
            </span>
          )}
          <Button
            variant="ghost"
            size="icon-sm"
            onClick={() => setCollapsed((value) => !value)}
            aria-label={collapsed ? "展开侧栏" : "收起侧栏"}
            className="text-muted-foreground"
          >
            {collapsed ? (
              <PanelLeftOpen className="size-4" />
            ) : (
              <PanelLeftClose className="size-4" />
            )}
          </Button>
        </div>

        <div
          className={cn(
            "flex-1 overflow-y-auto py-4",
            collapsed ? "px-2" : "px-3"
          )}
        >
          <SidebarNav collapsed={collapsed} />
        </div>

        {!collapsed && (
          <div className="m-3 rounded-xl border border-sidebar-border bg-gradient-to-br from-indigo-50 to-violet-50 p-4">
            <p className="text-sm font-medium text-indigo-900">检测服务运行中</p>
            <p className="mt-1 text-xs leading-relaxed text-indigo-700/80">
              图像与视频检测算法均已启用，可正常接收检测任务。
            </p>
          </div>
        )}
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex h-14 shrink-0 items-center gap-3 border-b border-border/70 bg-card/70 px-4 lg:hidden">
          <Sheet>
            <SheetTrigger asChild>
              <Button variant="outline" size="icon-sm" aria-label="打开菜单">
                <Menu className="size-4" />
              </Button>
            </SheetTrigger>
            <SheetContent side="left" className="w-64 p-0">
              <SheetHeader className="border-b border-border">
                <SheetTitle>管理端</SheetTitle>
              </SheetHeader>
              <div className="p-3">
                <SidebarNav />
              </div>
            </SheetContent>
          </Sheet>
          <span className="text-sm font-semibold">
            {current?.label ?? "管理端"}
          </span>
        </div>

        <div className="thin-scrollbar flex-1 overflow-y-auto">
          <div className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 lg:py-8">
            {children}
          </div>
        </div>
      </div>
    </div>
  );
}
