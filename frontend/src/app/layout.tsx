import type { Metadata } from "next";

import { Navbar } from "@/components/layout/navbar";
import { getSession } from "@/features/auth/get-session";
import { SessionProvider } from "@/features/auth/session-context";
import { AppProviders } from "@/providers/app-providers";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "人脸伪造检测助手",
    template: "%s · 人脸伪造检测助手",
  },
  description:
    "面向图像与视频的 AI 人脸伪造检测平台，支持换脸识别、深度伪造分析、检测记录管理与知识问答。",
  openGraph: {
    title: "人脸伪造检测助手",
    description:
      "面向图像与视频的 AI 人脸伪造检测平台，支持换脸识别、深度伪造分析与检测记录管理与知识问答。",
    type: "website",
    locale: "zh_CN",
  },
};

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const result = await getSession();
  const initialSession = result.status === "authenticated" ? result.session : null;

  return (
    <html lang="zh-CN">
      <body className="min-h-screen">
        <SessionProvider initialSession={initialSession}>
          <AppProviders>
            <Navbar />
            {children}
          </AppProviders>
        </SessionProvider>
      </body>
    </html>
  );
}
