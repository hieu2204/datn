"use client";

import { useRouter } from "next/navigation";
import { useTransition } from "react";
import { ErrorState } from "@/components/ui/states";

/** Lỗi tải của khối dựng ở máy chủ: Thử lại sẽ dựng lại trang mà không mất chỗ đang xem. */
export function LoadError({ message, className }: { message: string; className?: string }) {
  const router = useRouter();
  const [retrying, startRetry] = useTransition();
  return <ErrorState description={message} retrying={retrying} onRetry={() => startRetry(() => router.refresh())} className={className} />;
}
