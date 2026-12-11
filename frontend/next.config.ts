import type { NextConfig } from "next";

const isDev = process.env.NODE_ENV !== "production";

// 必须指向后端完整前缀（含 /api/v1），例如 http://127.0.0.1:8000/api/v1
const apiInternalUrl = (
  process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000/api/v1"
).replace(/\/$/, "");

const contentSecurityPolicy = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "media-src 'self' blob:",
  `connect-src 'self'${isDev ? " ws: wss:" : ""}`,
  "font-src 'self' data:",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const nextConfig: NextConfig = {
  reactStrictMode: true,
  async rewrites() {
    return [
      {
        // 浏览器侧路径已带 /api/v1，代理只替换 origin，避免重复拼接版本号
        source: "/api/v1/:path*",
        destination: `${apiInternalUrl}/:path*`,
      },
    ];
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          // 先以 Report-Only 上线，验证无高危违规后再切换为强制模式
          {
            key: "Content-Security-Policy-Report-Only",
            value: contentSecurityPolicy,
          },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          {
            key: "Permissions-Policy",
            value: "camera=(), microphone=(), geolocation=()",
          },
        ],
      },
    ];
  },
};

export default nextConfig;
