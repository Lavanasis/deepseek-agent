"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Loader2,
  MessageSquareText,
  Pencil,
  Plus,
  RotateCcw,
  Search,
  Trash2,
} from "lucide-react";
import { toast } from "sonner";

import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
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
import { useSession } from "@/features/auth/session-context";
import type { useConversationList } from "@/features/user/chat/hooks/use-conversations";
import { useChatStore } from "@/stores/chat-store";
import { cn, formatRelativeTime } from "@/lib/utils";

type ConversationListState = ReturnType<typeof useConversationList>;

export function ConversationSidebar({
  onNavigate,
  list,
}: {
  onNavigate?: () => void;
  list: ConversationListState;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const { user } = useSession();
  const activeId = useChatStore((state) => state.activeConversationId);
  const setActiveConversation = useChatStore((state) => state.setActiveConversation);
  const { conversations, loading, error, reload, rename, remove } = list;
  const [keyword, setKeyword] = useState("");
  const [renaming, setRenaming] = useState<{ id: string; title: string } | null>(
    null
  );
  const [renameValue, setRenameValue] = useState("");
  const [renamePending, setRenamePending] = useState(false);
  const [deleting, setDeleting] = useState<{ id: string; title: string } | null>(
    null
  );

  const filtered = useMemo(() => {
    if (!keyword.trim()) return conversations;
    const value = keyword.trim().toLowerCase();
    return conversations.filter((item) =>
      item.title.toLowerCase().includes(value)
    );
  }, [conversations, keyword]);

  const openRename = (id: string, title: string) => {
    setRenaming({ id, title });
    setRenameValue(title);
  };

  const submitRename = async () => {
    if (!renaming || renamePending) return;
    const title = renameValue.trim();
    if (!title) {
      toast.error("标题不能为空");
      return;
    }
    setRenamePending(true);
    try {
      await rename(renaming.id, title);
      setRenaming(null);
      toast.success("会话已重命名");
    } catch (cause) {
      toast.error(cause instanceof Error ? cause.message : "重命名失败");
    } finally {
      setRenamePending(false);
    }
  };

  const confirmDelete = async () => {
    if (!deleting) return;
    const target = deleting;
    setDeleting(null);
    try {
      await remove(target.id);
      toast.success("会话已删除");
      if (pathname === `/user/chat/${target.id}`) {
        router.push("/user/chat");
      }
    } catch (cause) {
      toast.error(cause instanceof Error ? cause.message : "删除失败");
    }
  };

  return (
    <div className="flex h-full flex-col">
      <div className="space-y-3 border-b border-border/70 p-3">
        <Button
          asChild
          className="w-full justify-start gap-2"
          onClick={() => {
            setActiveConversation(null);
            onNavigate?.();
          }}
        >
          <Link href="/user/chat">
            <Plus className="size-4" />
            新对话
          </Link>
        </Button>
        <div className="relative">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-3.5 -translate-y-1/2 text-muted-foreground" />
          <Input
            placeholder="搜索历史对话"
            className="h-8 pl-8 text-xs"
            value={keyword}
            onChange={(event) => setKeyword(event.target.value)}
          />
        </div>
      </div>

      <div className="thin-scrollbar flex-1 overflow-y-auto px-2 py-3">
        <p className="px-2 pb-2 text-xs font-medium text-muted-foreground">
          历史对话
        </p>

        {loading && conversations.length === 0 ? (
          <div className="space-y-2 px-1">
            {[0, 1, 2].map((index) => (
              <div key={index} className="flex items-center gap-2.5 px-1.5 py-2">
                <Skeleton className="size-4 rounded" />
                <div className="flex-1 space-y-1.5">
                  <Skeleton className="h-3 w-4/5" />
                  <Skeleton className="h-2.5 w-2/5" />
                </div>
              </div>
            ))}
          </div>
        ) : error ? (
          <div className="flex flex-col items-center gap-2 px-2 py-8 text-center">
            <p className="text-xs text-muted-foreground">{error}</p>
            <Button variant="outline" size="sm" onClick={() => void reload()}>
              <RotateCcw className="size-3.5" />
              重试
            </Button>
          </div>
        ) : filtered.length === 0 ? (
          <p className="px-2 py-8 text-center text-xs text-muted-foreground">
            {conversations.length === 0
              ? "还没有对话，开始提问吧"
              : "没有找到相关对话"}
          </p>
        ) : (
          <div className="space-y-0.5">
            {filtered.map((conversation) => {
              const href = `/user/chat/${conversation.id}`;
              const active =
                activeId === conversation.id || pathname === href;
              return (
                <div
                  key={conversation.id}
                  className={cn(
                    "group relative flex items-start rounded-lg transition-colors",
                    active
                      ? "bg-sidebar-accent text-sidebar-accent-foreground"
                      : "text-sidebar-foreground hover:bg-muted"
                  )}
                >
                  <Link
                    href={href}
                    onClick={() => {
                      setActiveConversation(conversation.id);
                      onNavigate?.();
                    }}
                    className="flex min-w-0 flex-1 items-start gap-2.5 py-2.5 pr-14 pl-2.5"
                  >
                    <MessageSquareText
                      className={cn(
                        "mt-0.5 size-4 shrink-0",
                        active ? "text-primary" : "text-muted-foreground"
                      )}
                    />
                    <div className="min-w-0 flex-1">
                      <div className="flex min-w-0 items-center gap-1.5">
                        <p className="truncate text-sm font-medium">
                          {conversation.title}
                        </p>
                        {conversation.caseId && (
                          <Badge
                            variant="secondary"
                            className="shrink-0 px-1.5 py-0 text-[10px]"
                          >
                            检测
                          </Badge>
                        )}
                      </div>
                      <p className="mt-0.5 flex items-center gap-1.5 text-xs text-muted-foreground">
                        <span>{formatRelativeTime(conversation.updatedAt)}</span>
                        <span>·</span>
                        <span>{conversation.messageCount} 条消息</span>
                      </p>
                    </div>
                  </Link>

                  <div className="absolute top-1.5 right-1 flex gap-0.5 opacity-0 transition-opacity group-hover:opacity-100 focus-within:opacity-100">
                    <Button
                      variant="ghost"
                      size="icon-sm"
                      className="size-6 text-muted-foreground"
                      aria-label={`重命名 ${conversation.title}`}
                      onClick={() => openRename(conversation.id, conversation.title)}
                    >
                      <Pencil className="size-3" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon-sm"
                      className="size-6 text-muted-foreground hover:text-destructive"
                      aria-label={`删除 ${conversation.title}`}
                      onClick={() =>
                        setDeleting({
                          id: conversation.id,
                          title: conversation.title,
                        })
                      }
                    >
                      <Trash2 className="size-3" />
                    </Button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      <div className="border-t border-border/70 p-3">
        <div className="flex items-center gap-2.5 rounded-lg px-1 py-1">
          <Avatar className="size-8">
            <AvatarFallback>
              {user?.displayName?.slice(0, 1) ?? "访"}
            </AvatarFallback>
          </Avatar>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium">
              {user?.displayName ?? "访客用户"}
            </p>
            <p className="truncate text-xs text-muted-foreground">
              {user?.username ?? "未登录"}
            </p>
          </div>
          <Badge variant="outline" className="shrink-0">
            {user?.role === "admin" ? "管理员" : "用户"}
          </Badge>
        </div>
      </div>

      <Dialog
        open={renaming !== null}
        onOpenChange={(open) => {
          if (!open) setRenaming(null);
        }}
      >
        <DialogContent className="max-w-sm">
          <DialogHeader>
            <DialogTitle>重命名会话</DialogTitle>
          </DialogHeader>
          <Input
            value={renameValue}
            maxLength={60}
            autoFocus
            onChange={(event) => setRenameValue(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") void submitRename();
            }}
          />
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setRenaming(null)}
              disabled={renamePending}
            >
              取消
            </Button>
            <Button onClick={() => void submitRename()} disabled={renamePending}>
              {renamePending && <Loader2 className="size-3.5 animate-spin" />}
              保存
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <AlertDialog
        open={deleting !== null}
        onOpenChange={(open) => {
          if (!open) setDeleting(null);
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>删除会话</AlertDialogTitle>
            <AlertDialogDescription>
              将永久删除「{deleting?.title}」及其全部消息与检测记录，该操作不可恢复。
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>取消</AlertDialogCancel>
            <AlertDialogAction onClick={() => void confirmDelete()}>
              删除
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
