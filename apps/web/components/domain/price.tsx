import { cn } from "@/lib/cn";
import { formatMoney } from "@/lib/format";

interface PriceProps {
  value: number;
  /** Giá khởi điểm: "Từ 150.000đ". */
  from?: boolean;
  className?: string;
}

export function Price({ value, from = false, className }: PriceProps) {
  return (
    <span className={cn("font-semibold tabular-nums whitespace-nowrap text-ink", className)}>
      {from && <span className="font-normal text-ink-muted">Từ </span>}
      {value === 0 ? "Miễn phí" : formatMoney(value)}
    </span>
  );
}
