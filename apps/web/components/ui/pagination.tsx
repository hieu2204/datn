import { ChevronLeft, ChevronRight } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

interface PaginationProps {
  page: number;
  pageSize: number;
  total: number;
  /** Chọn một trong hai: đổi trang bằng hàm, hoặc bằng liên kết (trang giữ bộ lọc trên URL). */
  onPageChange?: (page: number) => void;
  hrefFor?: (page: number) => string;
  /** Tên thứ đang đếm: "bác sĩ" → "Hiển thị 1–20 trên 37 bác sĩ". */
  unit?: string;
  className?: string;
}

/** Trang đầu, trang cuối và hai bên trang hiện tại; null là dấu ba chấm. */
function pageList(page: number, last: number): (number | null)[] {
  const kept = [...new Set([1, page - 1, page, page + 1, last])].filter((item) => item >= 1 && item <= last).sort((a, b) => a - b);
  return kept.flatMap((item, index) => {
    const gap = index === 0 ? 1 : item - (kept[index - 1] ?? item);
    if (gap === 2) return [item - 1, item];
    return gap > 2 ? [null, item] : [item];
  });
}

const itemClasses =
  "flex size-11 items-center justify-center rounded-md text-sm font-medium tabular-nums transition-colors lg:size-10 [&_svg]:size-4.5";

export function Pagination({ page, pageSize, total, onPageChange, hrefFor, unit = "kết quả", className }: PaginationProps) {
  const last = Math.max(1, Math.ceil(total / pageSize));

  function item(target: number, content: ReactNode, label: string, isCurrent = false) {
    const disabled = target < 1 || target > last;
    const classes = cn(
      itemClasses,
      isCurrent ? "bg-primary-600 text-on-primary" : "border border-line bg-surface text-ink hover:border-primary-600 hover:text-primary-700",
      disabled && "pointer-events-none opacity-40",
    );
    if (hrefFor && !disabled) {
      return (
        <Link href={hrefFor(target)} aria-label={label} aria-current={isCurrent ? "page" : undefined} className={classes}>
          {content}
        </Link>
      );
    }
    return (
      <button type="button" disabled={disabled} aria-label={label} aria-current={isCurrent ? "page" : undefined} onClick={onPageChange && (() => onPageChange(target))} className={classes}>
        {content}
      </button>
    );
  }

  if (total === 0) return null;
  const first = (page - 1) * pageSize + 1;
  return (
    <div className={cn("flex flex-col items-center justify-between gap-4 sm:flex-row", className)}>
      <p className="text-sm text-ink-muted">
        Hiển thị {first}–{Math.min(total, page * pageSize)} trên {total} {unit}
      </p>
      {last > 1 && (
        <nav aria-label="Phân trang">
          <ul className="flex items-center gap-1.5">
            <li>{item(page - 1, <ChevronLeft aria-hidden />, "Trang trước")}</li>
            {pageList(page, last).map((target, index) =>
              target === null ? (
                <li key={`gap-${index}`} aria-hidden className="hidden w-6 text-center text-ink-muted sm:block">
                  …
                </li>
              ) : (
                <li key={target} className={cn(target !== page && "hidden sm:block")}>
                  {item(target, target, `Trang ${target}`, target === page)}
                </li>
              ),
            )}
            <li>{item(page + 1, <ChevronRight aria-hidden />, "Trang sau")}</li>
          </ul>
        </nav>
      )}
    </div>
  );
}
