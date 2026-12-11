"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Eye, EyeOff, Loader2, LockKeyhole, UserRound } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { login as loginRequest } from "@/api/auth";
import { ApiError } from "@/api/client";
import { ApiCode } from "@/api/codes";
import { useSession } from "@/features/auth/session-context";

const loginSchema = z.object({
  username: z.string().min(1, "请输入账号"),
  password: z.string().min(1, "请输入密码"),
});

type LoginValues = z.infer<typeof loginSchema>;

function sanitizeRedirect(value: string | null) {
  if (!value) return null;
  if (!value.startsWith("/") || value.startsWith("//")) return null;
  return value;
}

function resolveLoginError(error: unknown): string {
  if (error instanceof ApiError) {
    switch (error.code) {
      case ApiCode.AUTH_INVALID_CREDENTIALS:
        return "账号或密码错误";
      case ApiCode.ACCOUNT_DISABLED:
        return "账号已被禁用";
      case ApiCode.RATE_LIMITED:
        return "尝试过于频繁，请稍后再试";
      case ApiCode.ORIGIN_NOT_ALLOWED:
        return "请求来源不被允许，请刷新页面重试";
      default:
        return error.message;
    }
  }
  return "登录失败，请稍后重试";
}

export function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { setSession } = useSession();
  const [showPassword, setShowPassword] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { username: "", password: "" },
  });

  const onSubmit = async (values: LoginValues) => {
    try {
      const session = await loginRequest(values);
      setSession(session);
      const redirect = sanitizeRedirect(searchParams.get("redirect"));
      const fallback =
        session.user.role === "admin" ? "/admin/analytics" : "/user/chat";
      toast.success(`欢迎回来，${session.user.displayName}`);
      router.replace(redirect ?? fallback);
      router.refresh();
    } catch (error) {
      toast.error(resolveLoginError(error));
    }
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-5" noValidate>
      <div className="space-y-2">
        <Label htmlFor="username">账号</Label>
        <div className="relative">
          <UserRound className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            id="username"
            autoComplete="username"
            placeholder="请输入账号"
            className="pl-9"
            aria-invalid={!!errors.username}
            aria-describedby={errors.username ? "username-error" : undefined}
            {...register("username")}
          />
        </div>
        {errors.username && (
          <p id="username-error" className="text-xs text-destructive">
            {errors.username.message}
          </p>
        )}
      </div>

      <div className="space-y-2">
        <Label htmlFor="password">密码</Label>
        <div className="relative">
          <LockKeyhole className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            id="password"
            type={showPassword ? "text" : "password"}
            autoComplete="current-password"
            placeholder="请输入密码"
            className="pr-10 pl-9"
            aria-invalid={!!errors.password}
            aria-describedby={errors.password ? "password-error" : undefined}
            {...register("password")}
          />
          <button
            type="button"
            onClick={() => setShowPassword((value) => !value)}
            className="absolute top-1/2 right-2.5 -translate-y-1/2 rounded p-1 text-muted-foreground transition-colors hover:text-foreground"
            aria-label={showPassword ? "隐藏密码" : "显示密码"}
          >
            {showPassword ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
          </button>
        </div>
        {errors.password && (
          <p id="password-error" className="text-xs text-destructive">
            {errors.password.message}
          </p>
        )}
      </div>

      <Button type="submit" className="w-full" size="lg" disabled={isSubmitting}>
        {isSubmitting && <Loader2 className="size-4 animate-spin" />}
        {isSubmitting ? "登录中..." : "登录"}
      </Button>

      <div className="rounded-lg border border-dashed border-border bg-muted/40 px-3 py-2.5 text-xs leading-relaxed text-muted-foreground">
        <p className="font-medium text-foreground">演示账号</p>
        <p>管理员：admin / Admin@123 · 普通用户：user / User@123</p>
      </div>

      <p className="text-center text-sm text-muted-foreground">
        还没有账号？
        <Link href="/register" className="ml-1 font-medium text-primary hover:underline">
          去注册
        </Link>
      </p>
    </form>
  );
}
