"use client";

import Link from "next/link";
import { Menu, MessageSquarePlus, ShieldCheck } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { ConversationSidebar } from "@/features/user/chat/conversation-sidebar";

export function UserShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex h-[calc(100vh-4rem)] overflow-hidden">
      <aside className="hidden w-72 shrink-0 border-r border-sidebar-border bg-sidebar lg:block">
        <ConversationSidebar />
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex h-12 shrink-0 items-center gap-3 border-b border-border/70 bg-card/70 px-3 lg:hidden">
          <Sheet>
            <SheetTrigger asChild>
              <Button variant="outline" size="icon-sm" aria-label="打开历史对话">
                <Menu className="size-4" />
              </Button>
            </SheetTrigger>
            <SheetContent side="left" className="w-72 p-0">
              <SheetHeader className="border-b border-border">
                <SheetTitle className="flex items-center gap-2">
                  <ShieldCheck className="size-4 text-primary" />
                  对话与历史
                </SheetTitle>
              </SheetHeader>
              <div className="h-[calc(100%-65px)]">
                <ConversationSidebar />
              </div>
            </SheetContent>
          </Sheet>
          <span className="flex min-w-0 flex-1 items-center gap-1.5 text-sm font-medium">
            <ShieldCheck className="size-4 shrink-0 text-primary" />
            <span className="truncate">人脸伪造检测助手</span>
          </span>
          <Button asChild variant="ghost" size="icon-sm" aria-label="新对话">
            <Link href="/user/chat">
              <MessageSquarePlus className="size-4" />
            </Link>
          </Button>
        </div>
        <div className="min-h-0 flex-1">{children}</div>
      </div>
    </div>
  );
}
