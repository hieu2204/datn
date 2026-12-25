"use client";

import { Calendar, ChevronLeft, ChevronRight } from "lucide-react";
import { useEffect, useRef } from "react";
import { cn } from "@/lib/cn";
import { formatDate, formatDayMonth, formatWeekdayNumber } from "@/lib/format";
import { dayStatusLabels, dayStatusShortLabels } from "@/lib/labels";
import type { Day } from "@/lib/api/types";
import { Button } from "@/components/ui/button";
import { CalendarPopover } from "@/components/ui/calendar";
import { Skeleton } from "@/components/ui/skeleton";

interface DayPickerProps {
  /** Đúng các ngày đang hiện (thường 7), lấy từ GET /doctors/{id}/slots. */
  days: readonly Day[];
  value: string | null;
  onChange: (date: string) => void;
  /** Chuyển cửa sổ ngày; không truyền thì ẩn mũi tên. */
  onPrevious?: () => void;
  onNext?: () => void;
  canGoPrevious?: boolean;
  canGoNext?: boolean;
  /** Có thì hiện nút "Chọn ngày khác" mở lịch tháng. */
  calendar?: { today: string; max: string; onPick: (date: string) => void };
  loading?: boolean;
  title?: string;
  /** Hiện số giờ trống dưới ngày. */
  showCount?: boolean;
  className?: string;
}

export function DayPicker({
  days,
  value,
  onChange,
  onPrevious,
  onNext,
  canGoPrevious = true,
  canGoNext = true,
  calendar,
  loading = false,
  title = "Chọn ngày khám",
  showCount = false,
  className,
}: DayPickerProps) {
  const track = useRef<HTMLDivElement>(null);
  // Trên mobile hàng ngày cuộn ngang: đưa ngày đang chọn vào tầm nhìn mà không cuộn cả trang.
  useEffect(() => {
    const row = track.current;
    const active = row?.querySelector<HTMLElement>('[aria-pressed="true"]');
    if (row && active) row.scrollTo({ left: active.offsetLeft - (row.clientWidth - active.clientWidth) / 2 });
  }, [value, days]);

  const first = days[0];
  const last = days.at(-1);
  return (
    <section aria-label={title} className={className}>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <h2 className="text-lg font-semibold">{title}</h2>
        <div className="flex items-center gap-2">
          {onPrevious && (
            <Button variant="secondary" size="icon" aria-label="Các ngày trước" disabled={!canGoPrevious || loading} onClick={onPrevious}>
              <ChevronLeft aria-hidden />
            </Button>
          )}
          {first && last && (
            <span aria-live="polite" className="hidden text-sm text-ink-muted tabular-nums sm:inline">
              {formatDayMonth(first.date)} – {formatDate(last.date)}
            </span>
          )}
          {onNext && (
            <Button variant="secondary" size="icon" aria-label="Các ngày sau" disabled={!canGoNext || loading} onClick={onNext}>
              <ChevronRight aria-hidden />
            </Button>
          )}
          {calendar && (
            <CalendarPopover
              value={value}
              today={calendar.today}
              min={calendar.today}
              max={calendar.max}
              onChange={calendar.onPick}
              trigger={
                <Button variant="secondary" aria-label="Chọn ngày khác" className="px-3 text-primary-700 sm:px-4">
                  <Calendar aria-hidden />
                  <span className="hidden sm:inline">Chọn ngày khác</span>
                </Button>
              }
            />
          )}
        </div>
      </div>
      <div ref={track} className="relative -mx-1 flex gap-2.5 overflow-x-auto px-1 py-1 scrollbar-none">
        {loading
          ? Array.from({ length: 7 }, (_, index) => <Skeleton key={index} className="h-17 min-w-17 flex-1 rounded-md" />)
          : days.map((day) => {
              const selected = day.date === value;
              const closed = day.status !== "open";
              const reason = day.note ?? dayStatusLabels[day.status];
              return (
                <button
                  key={day.date}
                  type="button"
                  data-testid={`day-${day.date}`}
                  data-status={day.status}
                  disabled={closed}
                  aria-pressed={selected}
                  title={closed ? reason : undefined}
                  onClick={() => onChange(day.date)}
                  className={cn(
                    "flex min-h-17 min-w-17 flex-1 flex-col items-center justify-center rounded-md border px-1.5 py-2 transition-[background-color,border-color,box-shadow]",
                    selected
                      ? "border-primary-600 bg-primary-600 text-on-primary shadow-sm"
                      : "border-line bg-surface text-ink hover:border-primary-600 hover:bg-primary-50",
                    closed && "border-transparent bg-muted text-ink-muted hover:border-transparent hover:bg-muted",
                  )}
                >
                  <span className={cn("text-13", !selected && "text-ink-muted")}>{formatWeekdayNumber(day.weekday, "short")}</span>{" "}
                  <span className="font-semibold tabular-nums">{formatDayMonth(day.date)}</span>{" "}
                  {(closed || showCount) && (
                    <span className={cn("text-xs whitespace-nowrap", !selected && "text-ink-muted")}>
                      {closed ? dayStatusShortLabels[day.status] : `${day.available_count} giờ`}
                    </span>
                  )}
                  {/* Chữ ngắn trong ô được nói đủ cho trình đọc màn hình. */}
                  <span className="sr-only">{closed ? `, ${reason}` : !showCount && `, còn ${day.available_count} giờ`}</span>
                </button>
              );
            })}
      </div>
    </section>
  );
}
