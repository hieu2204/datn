"use client";

import { useQuery } from "@tanstack/react-query";
import Image from "next/image";
import { api } from "@/lib/api/client";
import { Button } from "@/components/ui/button";

interface GoogleButtonProps {
  /** Trang mở lại sau khi đăng nhập. Bỏ trống: chính trang đang xem. */
  next?: string | null;
  /** Trang dựng ở máy chủ truyền sẵn để nút không hiện muộn; hộp thoại thì tự hỏi API. */
  enabled?: boolean;
}

/** Máy chủ chưa có mã ứng dụng Google thì không hiện gì. */
export function GoogleButton({ next, enabled }: GoogleButtonProps) {
  const { data } = useQuery({
    queryKey: ["google-enabled"],
    queryFn: async () => (await api.get("/auth/google")).enabled,
    enabled: enabled === undefined,
    staleTime: Infinity,
  });
  if (!(enabled ?? data)) return null;

  function open() {
    const target = next === undefined ? window.location.pathname + window.location.search : next;
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination -- đường dẫn API, chuyển tiếp sang Google
    window.location.assign(`${window.location.origin}/api/v1/auth/google/start${target ? `?next=${encodeURIComponent(target)}` : ""}`);
  }

  return (
    <Button variant="secondary" size="lg" fullWidth onClick={open} data-testid="google-login">
      <Image src="/images/google.svg" alt="" width={20} height={20} unoptimized />
      Tiếp tục với Google
    </Button>
  );
}
