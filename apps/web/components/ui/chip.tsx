"use client";

import { X } from "lucide-react";
import type { ComponentProps, ReactNode } from "react";
import { cn } from "@/lib/cn";

const base =
  "inline-flex min-h-11 items-center gap-1.5 rounded-full border px-3.5 text-sm font-medium whitespace-nowrap transition-colors lg:min-h-8.5";
const idle = "border-line bg-surface text-ink-muted hover:border-primary-600 hover:text-primary-700";
const active = "border-primary-600 bg-primary-50 text-primary-700";

interface ChipProps extends ComponentProps<"button"> {
  selected?: boolean;
}

/** Nút bấm dạng viên: lọc nhanh, gợi ý câu hỏi. Có `selected` thì thành nút bật/tắt. */
export function Chip({ selected, className, type, ...props }: ChipProps) {
  return <button type={type ?? "button"} aria-pressed={selected} className={cn(base, selected ? active : idle, "disabled:opacity-50", className)} {...props} />;
}

interface FilterChipProps {
  children: ReactNode;
  /** Tên đọc cho trình đọc màn hình, ví dụ "Tim mạch". */
  label: string;
  onRemove: () => void;
}

/** Bộ lọc đang áp dụng, bấm để bỏ. */
export function FilterChip({ children, label, onRemove }: FilterChipProps) {
  return (
    <button type="button" onClick={onRemove} aria-label={`Bỏ lọc ${label}`} className={cn(base, active, "hover:bg-primary-100")}>
      {children}
      <X aria-hidden className="size-3.5" />
    </button>
  );
}

interface ChipGroupProps<T extends string> {
  options: readonly { value: T; label: ReactNode; disabled?: boolean }[];
  value: T;
  onValueChange: (value: T) => void;
  "aria-label": string;
  className?: string;
}

/** Chọn một trong vài giá trị ngắn, ví dụ Cả ngày / Sáng / Chiều. */
export function ChipGroup<T extends string>({ options, value, onValueChange, className, ...aria }: ChipGroupProps<T>) {
  return (
    <div role="group" {...aria} className={cn("flex flex-wrap gap-2", className)}>
      {options.map((option) => (
        <Chip key={option.value} selected={option.value === value} disabled={option.disabled} onClick={() => onValueChange(option.value)}>
          {option.label}
        </Chip>
      ))}
    </div>
  );
}
