import path from "node:path";
import type { NextConfig } from "next";

// Không gửi số liệu sử dụng cho Vercel.
process.env.NEXT_TELEMETRY_DISABLED ??= "1";

// Rewrite được ghi cứng lúc build: đổi API_INTERNAL_URL thì phải build lại.
const apiOrigin = process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8010";

const isDev = process.env.NODE_ENV !== "production";

/**
 * Trang được dựng sẵn nên không gắn nonce theo từng lượt tải được: script nội tuyến của Next và next-themes cần
 * 'unsafe-inline'. Bù lại, script-src-attr chặn mọi onerror=, onclick=... và không nạp được mã hay gửi dữ liệu ra ngoài.
 */
const contentSecurityPolicy = Object.entries({
  "default-src": "'self'",
  "script-src": `'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""}`,
  "script-src-attr": "'none'",
  "style-src": "'self' 'unsafe-inline'",
  "img-src": "'self' data: blob:",
  "font-src": "'self'",
  "connect-src": `'self'${isDev ? " ws://localhost:3100 ws://127.0.0.1:3100" : ""}`,
  "frame-src": "'self'",
  "worker-src": "'self' blob:",
  "manifest-src": "'self'",
  "object-src": "'none'",
  "base-uri": "'self'",
  "form-action": "'self'",
  "frame-ancestors": "'none'",
})
  .map(([name, value]) => `${name} ${value}`)
  .join("; ");

const nextConfig: NextConfig = {
  // Nén sẽ gom các mẩu SSE của chat lại.
  compress: false,
  poweredByHeader: false,
  // Máy phát triển ít RAM: hạn chế số tiến trình lúc build.
  experimental: { cpus: 2 },
  turbopack: { root: path.resolve(import.meta.dirname) },
  images: { formats: ["image/webp"], qualities: [75, 85] },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${apiOrigin}/api/:path*` }];
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Content-Security-Policy", value: contentSecurityPolicy },
          { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
          { key: "Permissions-Policy", value: "camera=(self), microphone=(), geolocation=(), payment=(), usb=()" },
        ],
      },
    ];
  },
};

export default nextConfig;
