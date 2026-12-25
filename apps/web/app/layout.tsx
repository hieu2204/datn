import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import { fontVariables } from "./fonts";
import "./globals.css";
import { Providers } from "./providers";

export const metadata: Metadata = {
  metadataBase: new URL(process.env.WEB_ORIGIN ?? "http://localhost:3100"),
  title: { default: "Bệnh viện An Tâm", template: "%s · Bệnh viện An Tâm" },
  description: "Đặt lịch khám trực tuyến, quản lý lịch hẹn và hỏi trợ lý AI trong một nơi. Đồ án tốt nghiệp, dữ liệu minh họa.",
  robots: { index: false, follow: false },
  // Số trong trang có liên kết tel: riêng, không để iOS tự đổi mã lịch thành số điện thoại.
  formatDetection: { telephone: false },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  colorScheme: "light dark",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    // next-themes gắn lớp .dark trước khi React chạy nên thuộc tính của <html> lệch là chủ ý.
    <html lang="vi" className={fontVariables} suppressHydrationWarning>
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
