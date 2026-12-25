"use client";

import { Star } from "lucide-react";
import { useId, useState } from "react";
import { cn } from "@/lib/cn";
import { formatDecimal, formatNumber } from "@/lib/format";
import { Progress } from "@/components/ui/progress";

interface RatingProps {
  value: number;
  count?: number;
  className?: string;
}

/** "★ 4,9  128 đánh giá" */
export function Rating({ value, count, className }: RatingProps) {
  if (count === 0) return <span className={cn("text-13 text-ink-muted", className)}>Chưa có đánh giá</span>;
  return (
    <span className={cn("inline-flex items-center gap-2 text-13", className)}>
      <span className="inline-flex items-center gap-1 font-medium text-accent-600">
        <Star aria-hidden className="size-3.5 fill-current" />
        <span className="sr-only">Điểm đánh giá </span>
        {formatDecimal(value)}
      </span>
      {count !== undefined && <span className="text-ink-muted">{formatNumber(count)} đánh giá</span>}
    </span>
  );
}

export function Stars({ value, size = "sm", className }: { value: number; size?: "sm" | "md"; className?: string }) {
  return (
    <span role="img" aria-label={`${formatDecimal(value, Number.isInteger(value) ? 0 : 1)} trên 5 sao`} className={cn("inline-flex gap-0.5 text-accent-600", className)}>
      {[1, 2, 3, 4, 5].map((star) => (
        <Star key={star} aria-hidden className={cn(size === "sm" ? "size-4" : "size-5", star <= Math.round(value) && "fill-current")} strokeWidth={1.5} />
      ))}
    </span>
  );
}

const ratingWords = ["", "Rất tệ", "Chưa tốt", "Tạm được", "Tốt", "Rất tốt"];

interface RatingInputProps {
  label: string;
  value: number;
  onChange: (value: number) => void;
  size?: "sm" | "lg";
  className?: string;
}

/** Chọn 1 đến 5 sao; bên dưới là nhóm radio thật nên dùng được bằng bàn phím. */
export function RatingInput({ label, value, onChange, size = "sm", className }: RatingInputProps) {
  const name = useId();
  const [hovered, setHovered] = useState(0);
  const shown = hovered || value;
  return (
    <fieldset className={cn("flex flex-wrap items-center gap-x-4 gap-y-1", className)}>
      <legend className={cn("float-left text-sm font-medium text-ink", size === "sm" ? "w-40" : "sr-only")}>{label}</legend>
      <span className="flex" onMouseLeave={() => setHovered(0)}>
        {[1, 2, 3, 4, 5].map((star) => (
          <label
            key={star}
            onMouseEnter={() => setHovered(star)}
            className="flex size-11 cursor-pointer items-center justify-center rounded-8 text-accent-600 has-focus-visible:outline-2 has-focus-visible:outline-ring lg:size-9"
          >
            <input type="radio" name={name} value={star} checked={value === star} onChange={() => onChange(star)} className="sr-only" />
            <Star aria-hidden className={cn("transition-transform", size === "sm" ? "size-6" : "size-9", star <= shown && "fill-current", star === hovered && "scale-110")} strokeWidth={1.5} />
            <span className="sr-only">{`${star} sao, ${ratingWords[star]}`}</span>
          </label>
        ))}
      </span>
      <span aria-hidden className="text-13 text-ink-muted">
        {ratingWords[shown]}
      </span>
    </fieldset>
  );
}

/** Thanh phân bố 5 → 1 sao ở hồ sơ bác sĩ. */
export function RatingDistribution({ distribution, className }: { distribution: { [star: string]: number | undefined }; className?: string }) {
  const counts = [5, 4, 3, 2, 1].map((star) => ({ star, count: distribution[star] ?? 0 }));
  const total = counts.reduce((sum, { count }) => sum + count, 0);
  return (
    <ul className={cn("flex flex-col gap-2", className)}>
      {counts.map(({ star, count }) => (
        <li key={star} className="flex items-center gap-3 text-13 text-ink-muted">
          <span className="flex w-7 shrink-0 items-center gap-1">
            {star}
            <Star aria-hidden className="size-3 fill-current" />
          </span>
          <Progress value={count} max={Math.max(1, total)} size="md" label={`${star} sao`} />
          <span className="w-8 shrink-0 text-right tabular-nums">{count}</span>
        </li>
      ))}
    </ul>
  );
}
