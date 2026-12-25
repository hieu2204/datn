import { Check } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import { slotStatusLabels } from "@/lib/labels";
import type { Slot, SlotRef } from "@/lib/api/types";

const slotBase =
  "inline-flex items-center justify-center gap-1.5 border font-medium tabular-nums transition-[background-color,border-color,color,box-shadow] duration-150";
const slotFree = "border-line bg-surface text-ink hover:border-primary-600 hover:bg-primary-50 hover:text-primary-700 hover:shadow-xs";

export const slotTestId = (time: string) => `slot-${time.replace(":", "")}`;

interface SlotGridProps {
  slots: readonly Slot[];
  /** `starts_at` của giờ đang chọn. */
  value?: string | null;
  onSelect: (slot: Slot) => void;
  /** `starts_at` của giờ đang chờ máy chủ giữ chỗ: khóa cả lưới, giờ đó nhấp nháy. */
  pending?: string | null;
  disabled?: boolean;
  /** `compact`: lưới nhỏ trong thẻ đặt lịch ở hồ sơ bác sĩ và chat. */
  size?: "default" | "compact";
  className?: string;
}

/** Lưới giờ khám, tách buổi sáng và chiều. */
export function SlotGrid({ slots, value, onSelect, pending = null, disabled = false, size = "default", className }: SlotGridProps) {
  const sessions = [
    { key: "morning", label: size === "compact" ? "Sáng" : "Buổi sáng" },
    { key: "afternoon", label: size === "compact" ? "Chiều" : "Buổi chiều" },
  ] as const;
  return (
    <div className={cn("flex flex-col", size === "compact" ? "gap-4" : "gap-6", className)} aria-busy={pending !== null || undefined}>
      {sessions.map(({ key, label }) => {
        const items = slots.filter((slot) => slot.session === key);
        if (items.length === 0) return null;
        return (
          <section key={key} aria-label={`Giờ khám ${label.toLocaleLowerCase("vi")}`}>
            <h3 className={cn(size === "compact" ? "mb-2 text-sm text-ink-muted" : "mb-3 font-semibold")}>{label}</h3>
            <div className={cn("grid gap-2.5", size === "compact" ? "grid-cols-[repeat(auto-fill,minmax(4.75rem,1fr))]" : "grid-cols-3 sm:grid-cols-4 lg:grid-cols-6")}>
              {items.map((slot) => {
                const selected = slot.starts_at === value;
                // Giờ mình đang giữ vẫn bấm lại được dù trạng thái là "held".
                const taken = slot.status !== "available" && !slot.held_by_me;
                const statusText = slot.held_by_me ? "Bạn đang giữ" : slotStatusLabels[slot.status];
                return (
                  <button
                    key={slot.starts_at}
                    type="button"
                    data-testid={slotTestId(slot.time)}
                    data-status={slot.status}
                    disabled={taken || disabled || pending !== null}
                    aria-pressed={selected}
                    aria-label={`${slot.time}, ${selected ? "đang chọn" : statusText.toLocaleLowerCase("vi")}`}
                    title={taken ? statusText : undefined}
                    onClick={() => onSelect(slot)}
                    className={cn(
                      slotBase,
                      size === "compact" ? "h-11 rounded-8 text-sm lg:h-9" : "h-12 rounded-md text-base lg:h-11 lg:text-sm",
                      selected ? "border-primary-600 bg-primary-600 text-on-primary shadow-sm" : slotFree,
                      taken && "border-transparent bg-muted text-ink-muted line-through",
                      !taken && !selected && slot.held_by_me && "border-warning bg-warning-bg text-warning",
                      (disabled || pending !== null) && !taken && !selected && "cursor-not-allowed opacity-60",
                      pending === slot.starts_at && "animate-shimmer border-primary-600 opacity-100",
                    )}
                  >
                    {selected && <Check aria-hidden className="size-4" strokeWidth={2.5} />}
                    {slot.time}
                  </button>
                );
              })}
            </div>
          </section>
        );
      })}
    </div>
  );
}

const legend: { label: string; swatch: string }[] = [
  { label: "Còn trống", swatch: "border border-line-strong bg-surface" },
  { label: "Đang chọn", swatch: "bg-primary-600" },
  { label: "Đã có người đặt", swatch: "bg-muted ring-1 ring-line ring-inset" },
];

export function SlotLegend({ className }: { className?: string }) {
  return (
    <ul className={cn("flex flex-wrap gap-x-5 gap-y-2 text-13 text-ink-muted", className)}>
      {legend.map(({ label, swatch }) => (
        <li key={label} className="flex items-center gap-2">
          <span aria-hidden className={cn("size-4.5 rounded-full", swatch)} />
          {label}
        </li>
      ))}
    </ul>
  );
}

interface SlotChipsProps {
  slots: readonly SlotRef[];
  /** Chọn một trong hai: liên kết sang trang đặt lịch hoặc xử lý tại chỗ (giờ gợi ý khi SLOT_TAKEN). */
  hrefFor?: (slot: SlotRef) => string;
  onSelect?: (slot: SlotRef) => void;
  empty?: ReactNode;
  tone?: "outline" | "soft";
  className?: string;
}

/** Hàng giờ trống gần nhất trên thẻ bác sĩ, thẻ chat và gợi ý thay thế. */
export function SlotChips({ slots, hrefFor, onSelect, empty = "Chưa có giờ trống", tone = "outline", className }: SlotChipsProps) {
  if (slots.length === 0) return <p className={cn("text-sm text-ink-muted", className)}>{empty}</p>;
  const classes = cn(
    slotBase,
    "h-11 min-w-18 rounded-8 px-3 text-sm lg:h-9",
    tone === "soft" ? "border-transparent bg-primary-50 text-ink hover:bg-primary-100 hover:text-primary-700" : slotFree,
  );
  return (
    <ul className={cn("flex flex-wrap gap-2", className)}>
      {slots.map((slot) => (
        <li key={slot.starts_at}>
          {hrefFor ? (
            <Link href={hrefFor(slot)} aria-label={`Đặt giờ ${slot.time}`} className={classes}>
              {slot.time}
            </Link>
          ) : (
            <button type="button" data-testid={slotTestId(slot.time)} onClick={() => onSelect?.(slot)} className={classes}>
              {slot.time}
            </button>
          )}
        </li>
      ))}
    </ul>
  );
}
