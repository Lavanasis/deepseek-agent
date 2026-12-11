"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Eye, EyeOff, Loader2 } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { register as registerRequest } from "@/api/auth";
import { ApiError } from "@/api/client";
import { ApiCode } from "@/api/codes";
import { useSession } from "@/features/auth/session-context";

const registerSchema = z
  .object({
    username: z
      .string()
      .min(3, "用户名至少 3 位")
      .max(20, "用户名最多 20 位")
      .regex(/^[a-zA-Z0-9_]+$/, "仅支持字母、数字与下划线"),
    displayName: z.string().min(1, "请输入昵称").max(20, "昵称最多 20 位"),
    password: z
      .string()
      .min(8, "密码至少 8 位")
      .regex(/[a-zA-Z]/, "密码需包含字母")
      .regex(/\d/, "密码需包含数字"),
    confirmPassword: z.string().min(1, "请再次输入密码"),
  })
  .refine((values) => values.password === values.confirmPassword, {
    path: ["confirmPassword"],
    message: "两次输入的密码不一致",
  });

type RegisterValues = z.infer<typeof registerSchema>;

export function RegisterForm() {
  const router = useRouter();
  const { setSession } = useSession();
  const [showPassword, setShowPassword] = useState(false);

  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<RegisterValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      username: "",
      displayName: "",
      password: "",
      confirmPassword: "",
    },
  });

  const onSubmit = async (values: RegisterValues) => {
    try {
      const session = await registerRequest({
        username: values.username,
        displayName: values.displayName,
        password: values.password,
      });
      setSession(session);
      toast.success("注册成功，已自动登录");
      router.replace("/user/chat");
      router.refresh();
    } catch (error) {
      if (error instanceof ApiError && error.code === ApiCode.USERNAME_TAKEN) {
        setError("username", { message: "该用户名已被注册" });
        return;
      }
      if (error instanceof ApiError) {
        toast.error(error.message);
        return;
      }
      toast.error("注册失败，请稍后重试");
    }
  };

  const fieldError = (name: keyof RegisterValues) => {
    const error = errors[name];
    if (!error) return null;
    return (
      <p id={`${name}-error`} className="text-xs text-destructive">
        {error.message}
      </p>
    );
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-5" noValidate>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-2">
          <Label htmlFor="username">用户名</Label>
          <Input
            id="username"
            autoComplete="username"
            placeholder="3-20 位字母数字下划线"
            aria-invalid={!!errors.username}
            aria-describedby={errors.username ? "username-error" : undefined}
            {...register("username")}
          />
          {fieldError("username")}
        </div>
        <div className="space-y-2">
          <Label htmlFor="displayName">昵称</Label>
          <Input
            id="displayName"
            placeholder="展示名称"
            aria-invalid={!!errors.displayName}
            aria-describedby={
              errors.displayName ? "displayName-error" : undefined
            }
            {...register("displayName")}
          />
          {fieldError("displayName")}
        </div>
      </div>

      <div className="space-y-2">
        <Label htmlFor="password">密码</Label>
        <div className="relative">
          <Input
            id="password"
            type={showPassword ? "text" : "password"}
            autoComplete="new-password"
            placeholder="至少 8 位，包含字母与数字"
            className="pr-10"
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
        {fieldError("password")}
        <ul className="grid gap-1 text-xs text-muted-foreground sm:grid-cols-2">
          <li>· 至少 8 个字符</li>
          <li>· 同时包含字母与数字</li>
        </ul>
      </div>

      <div className="space-y-2">
        <Label htmlFor="confirmPassword">确认密码</Label>
        <Input
          id="confirmPassword"
          type={showPassword ? "text" : "password"}
          autoComplete="new-password"
          placeholder="再次输入密码"
          aria-invalid={!!errors.confirmPassword}
          aria-describedby={
            errors.confirmPassword ? "confirmPassword-error" : undefined
          }
          {...register("confirmPassword")}
        />
        {fieldError("confirmPassword")}
      </div>

      <Button type="submit" className="w-full" size="lg" disabled={isSubmitting}>
        {isSubmitting && <Loader2 className="size-4 animate-spin" />}
        {isSubmitting ? "注册中..." : "注册并登录"}
      </Button>

      <p className="text-center text-sm text-muted-foreground">
        已有账号？
        <Link href="/login" className="ml-1 font-medium text-primary hover:underline">
          去登录
        </Link>
      </p>
    </form>
  );
}
