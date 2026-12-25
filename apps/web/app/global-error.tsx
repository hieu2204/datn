"use client";

import { ErrorState } from "@/components/ui/states";
import { fontVariables } from "./fonts";
import "./globals.css";

/** Lỗi ở chính layout gốc: không còn Providers nên chỉ dùng phần tử tĩnh. */
export default function GlobalError({ error, retry }: { error: unknown; retry: () => void }) {
  return (
    <html lang="vi" className={fontVariables}>
      <body>
        <main className="flex min-h-dvh items-center justify-center">
          <ErrorState error={error} title="Trang này chưa mở được" onRetry={retry} />
        </main>
      </body>
    </html>
  );
}
