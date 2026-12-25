import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

interface InfoListProps {
  /** Mục có `value` rỗng (null, undefined) tự ẩn. */
  items: readonly { icon?: LucideIcon; label: string; value: ReactNode }[];
  className?: string;
}

/** Các dòng "icon nhãn ........ giá trị" của thẻ tóm tắt và chi tiết lịch hẹn. */
export function InfoList({ items, className }: InfoListProps) {
  return (
    <dl className={cn("flex flex-col gap-3 text-sm", className)}>
      {items
        .filter(({ value }) => value !== null && value !== undefined && value !== "")
        .map(({ icon: Icon, label, value }) => (
          <div key={label} className="flex items-start justify-between gap-4">
            <dt className="flex shrink-0 items-center gap-2 text-ink-muted">
              {Icon && <Icon aria-hidden className="size-4" />}
              {label}
            </dt>
            <dd className="min-w-0 text-right font-medium wrap-break-word text-ink">{value}</dd>
          </div>
        ))}
    </dl>
  );
}
