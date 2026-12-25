"use client";

import { Clock } from "lucide-react";
import { useEffect, useRef } from "react";
import { cn } from "@/lib/cn";
import { useServerNow } from "@/lib/clock";
import { formatCountdown } from "@/lib/format";

interface HoldCountdownProps {
  /** `expires_at` của giữ chỗ. Giờ máy chủ lấy từ lib/clock, không cần truyền `server_now`. */
  expiresAt: string;
  /** Gọi đúng một lần khi hết giờ. */
  onExpire?: () => void;
  appearance?: "banner" | "badge";
  /** Chữ thêm trước đồng hồ ở dạng banner, ví dụ "09:00 · T3 15/12". */
  prefix?: string;
  className?: string;
}

/** Mốc đọc cho trình đọc màn hình: chỉ đổi câu ở 2 phút, 1 phút và khi hết giờ. */
function announcement(seconds: number): string {
  if (seconds <= 0) return "Đã hết thời gian giữ chỗ.";
  if (seconds <= 60) return "Còn dưới 1 phút giữ chỗ.";
  if (seconds <= 120) return "Còn dưới 2 phút giữ chỗ.";
  return "";
}

export function HoldCountdown({ expiresAt, onExpire, appearance = "banner", prefix, className }: HoldCountdownProps) {
  const now = useServerNow();
  const remaining = now === null ? null : Date.parse(expiresAt) - now;
  const expired = remaining !== null && remaining <= 0;
  const urgent = remaining !== null && remaining <= 120_000;

  const notifiedFor = useRef<string | null>(null);
  useEffect(() => {
    if (!expired || notifiedFor.current === expiresAt) return;
    notifiedFor.current = expiresAt;
    onExpire?.();
  }, [expired, expiresAt, onExpire]);

  const clock = remaining === null ? "--:--" : formatCountdown(remaining);
  const live = (
    <span role="status" className="sr-only">
      {remaining === null ? "" : announcement(Math.ceil(remaining / 1000))}
    </span>
  );

  if (appearance === "badge") {
    return (
      <span
        data-testid="hold-countdown"
        className={cn(
          "inline-flex h-7 items-center rounded-full px-3 text-13 font-medium tabular-nums",
          expired ? "bg-danger-bg text-danger" : urgent ? "bg-warning-bg text-warning" : "bg-muted text-ink-muted",
          className,
        )}
      >
        {expired ? "Hết giờ giữ chỗ" : `Giữ chỗ còn ${clock}`}
        {live}
      </span>
    );
  }
  return (
    <div
      data-testid="hold-countdown"
      className={cn("flex items-center gap-3 rounded-md px-3.5 py-3 text-sm", expired ? "bg-danger-bg text-danger" : "bg-warning-bg text-warning", className)}
    >
      <Clock aria-hidden className="size-5 shrink-0" />
      <p>
        {prefix && <span className="font-semibold">{prefix} · </span>}
        {expired ? (
          "Đã hết thời gian giữ chỗ. Hãy chọn lại giờ khám."
        ) : (
          <>
            Giữ chỗ còn <span className="font-semibold tabular-nums">{clock}</span>
            {!prefix && ". Hoàn tất đặt lịch trước khi hết giờ."}
          </>
        )}
      </p>
      {live}
    </div>
  );
}
