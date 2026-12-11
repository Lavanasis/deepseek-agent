"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { usePathname, useRouter } from "next/navigation";
import { toast } from "sonner";

import type { Session, User } from "@/types/auth";

export type SessionStatus = "unknown" | "authenticated" | "unauthenticated";

interface SessionContextValue {
  user: User | null;
  session: Session | null;
  status: SessionStatus;
  isAuthenticated: boolean;
  setSession: (session: Session | null) => void;
}

const SessionContext = createContext<SessionContextValue | null>(null);

export function SessionProvider({
  initialSession,
  children,
}: {
  initialSession: Session | null;
  children: React.ReactNode;
}) {
  const router = useRouter();
  const pathname = usePathname();
  const [session, setSessionState] = useState<Session | null>(initialSession);

  const setSession = useCallback((next: Session | null) => {
    setSessionState(next);
  }, []);

  useEffect(() => {
    const handleExpired = () => {
      setSessionState(null);
      toast.error("登录状态已失效，请重新登录");
      if (pathname?.startsWith("/admin") || pathname?.startsWith("/user")) {
        router.replace(`/login?redirect=${encodeURIComponent(pathname)}`);
      }
    };

    window.addEventListener("auth:session-expired", handleExpired);
    return () => window.removeEventListener("auth:session-expired", handleExpired);
  }, [pathname, router]);

  const value = useMemo<SessionContextValue>(
    () => ({
      user: session?.user ?? null,
      session,
      status: session ? "authenticated" : "unauthenticated",
      isAuthenticated: Boolean(session?.user),
      setSession,
    }),
    [session, setSession]
  );

  return (
    <SessionContext.Provider value={value}>{children}</SessionContext.Provider>
  );
}

export function useSession(): SessionContextValue {
  const context = useContext(SessionContext);
  if (!context) {
    throw new Error("useSession 必须在 SessionProvider 内使用");
  }
  return context;
}
