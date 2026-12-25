"use client";

import { Calendar as CalendarIcon, ChevronDown, ChevronLeft, ChevronRight } from "lucide-react";
import { Popover } from "radix-ui";
import { useId, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { cn } from "@/lib/cn";
import { addDays, formatDateLong, formatWeekdayNumber, weekdayOf } from "@/lib/format";
import { Button } from "./button";
import { useFieldLabelId, useFieldProps } from "./field";
import { controlClasses } from "./input";

interface CalendarProps {
  /** Mọi ngày là `YYYY-MM-DD` theo giờ Việt Nam. */
  value: string | null;
  onChange: (date: string) => void;
  /** Hôm nay theo giờ máy chủ. */
  today: string;
  min?: string;
  max?: string;
  /** Trả về lý do không chọn được, ví dụ "Bác sĩ nghỉ"; null là chọn được. */
  disabledReason?: (date: string) => string | null;
}

const monthOf = (date: string) => date.slice(0, 7);

function shiftMonth(month: string, step: number): string {
  const [year = 0, index = 1] = month.split("-").map(Number);
  return new Date(Date.UTC(year, index - 1 + step, 1)).toISOString().slice(0, 7);
}

function monthDays(month: string): string[] {
  const first = `${month}-01`;
  const days: string[] = [];
  for (let day = first; monthOf(day) === month; day = addDays(day, 1)) days.push(day);
  return days;
}

/** Lịch tháng: mũi tên trái/phải đổi ngày, lên/xuống đổi tuần, PageUp/PageDown đổi tháng. */
export function Calendar({ value, onChange, today, min, max, disabledReason }: CalendarProps) {
  const [focusDate, setFocusDate] = useState(value ?? (min && min > today ? min : today));
  const grid = useRef<HTMLDivElement>(null);
  const month = monthOf(focusDate);
  const days = monthDays(month);

  const reasonFor = (date: string) => {
    if (min && date < min) return "Đã qua";
    if (max && date > max) return "Quá hạn đặt trước";
    return disabledReason?.(date) ?? null;
  };

  const clamp = (date: string) => (min && date < min ? min : max && date > max ? max : date);

  function moveTo(date: string) {
    const next = clamp(date);
    setFocusDate(next);
    requestAnimationFrame(() => grid.current?.querySelector<HTMLElement>(`[data-date="${next}"]`)?.focus());
  }

  function handleKey(event: KeyboardEvent) {
    const steps: Record<string, number> = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 };
    const step = steps[event.key];
    if (step !== undefined) moveTo(addDays(focusDate, step));
    else if (event.key === "PageUp") moveTo(`${shiftMonth(month, -1)}-01`);
    else if (event.key === "PageDown") moveTo(`${shiftMonth(month, 1)}-01`);
    else return;
    event.preventDefault();
  }

  const canGoBack = !min || month > monthOf(min);
  const canGoForward = !max || month < monthOf(max);
  return (
    <div className="w-full max-w-80">
      <div className="mb-3 flex items-center justify-between">
        <Button variant="ghost" size="icon-sm" aria-label="Tháng trước" disabled={!canGoBack} onClick={() => setFocusDate(clamp(`${shiftMonth(month, -1)}-01`))}>
          <ChevronLeft aria-hidden />
        </Button>
        <p aria-live="polite" className="text-sm font-semibold">
          Tháng {month.slice(5)}/{month.slice(0, 4)}
        </p>
        <Button variant="ghost" size="icon-sm" aria-label="Tháng sau" disabled={!canGoForward} onClick={() => setFocusDate(clamp(`${shiftMonth(month, 1)}-01`))}>
          <ChevronRight aria-hidden />
        </Button>
      </div>
      <div aria-hidden className="mb-1 grid grid-cols-7 text-center text-xs font-medium text-ink-muted">
        {[1, 2, 3, 4, 5, 6, 7].map((weekday) => (
          <span key={weekday} className="py-1">
            {formatWeekdayNumber(weekday, "short")}
          </span>
        ))}
      </div>
      <div ref={grid} role="group" aria-label={`Các ngày trong tháng ${month.slice(5)}/${month.slice(0, 4)}`} onKeyDown={handleKey} className="grid grid-cols-7 gap-1">
        {days.map((date, index) => {
          const reason = reasonFor(date);
          const selected = date === value;
          return (
            <button
              key={date}
              type="button"
              data-date={date}
              // aria-disabled thay cho disabled để bàn phím vẫn tới được và nghe lý do.
              aria-disabled={reason ? true : undefined}
              aria-pressed={selected}
              aria-current={date === today ? "date" : undefined}
              aria-label={`${formatDateLong(date)}${reason ? `, ${reason}` : ""}`}
              title={reason ?? undefined}
              tabIndex={date === focusDate ? 0 : -1}
              onClick={() => {
                setFocusDate(date);
                if (!reason) onChange(date);
              }}
              style={index === 0 ? { gridColumnStart: weekdayOf(date) } : undefined}
              className={cn(
                "flex aspect-square min-h-10 items-center justify-center rounded-8 text-sm font-medium tabular-nums transition-colors",
                selected ? "bg-primary-600 text-on-primary" : "text-ink hover:bg-primary-50 hover:text-primary-700",
                !selected && date === today && "ring-1 ring-primary-400 ring-inset",
                reason && "cursor-not-allowed text-ink-muted line-through opacity-60 hover:bg-transparent hover:text-ink-muted",
              )}
            >
              {Number(date.slice(8))}
            </button>
          );
        })}
      </div>
    </div>
  );
}

interface CalendarPopoverProps extends CalendarProps {
  trigger: ReactNode;
  align?: "start" | "end";
}

/** Lịch tháng bật ra từ một nút bất kỳ, ví dụ "Chọn ngày khác". */
export function CalendarPopover({ trigger, align = "end", onChange, ...calendar }: CalendarPopoverProps) {
  const [open, setOpen] = useState(false);
  return (
    <Popover.Root open={open} onOpenChange={setOpen}>
      <Popover.Trigger asChild>{trigger}</Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          align={align}
          sideOffset={8}
          collisionPadding={12}
          aria-label="Chọn ngày"
          className="z-60 w-[min(20rem,calc(100vw-1.5rem))] rounded-16 border border-line bg-surface p-4 shadow-lg data-[state=open]:animate-pop-in"
        >
          <Calendar
            {...calendar}
            onChange={(date) => {
              onChange(date);
              setOpen(false);
            }}
          />
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}

interface DatePickerProps extends CalendarProps {
  placeholder?: string;
  id?: string;
  disabled?: boolean;
  className?: string;
  "aria-label"?: string;
}

/** Ô chọn ngày trong biểu mẫu và bộ lọc. */
export function DatePicker({ placeholder = "Chọn ngày", id, disabled, className, value, "aria-label": ariaLabel, ...calendar }: DatePickerProps) {
  const field = useFieldProps({ id });
  const labelId = useFieldLabelId();
  const valueId = useId();
  const text = value ? formatDateLong(value) : placeholder;
  return (
    <CalendarPopover
      {...calendar}
      value={value}
      align="start"
      trigger={
        <button
          type="button"
          id={field.id}
          aria-describedby={field["aria-describedby"]}
          aria-label={ariaLabel ? `${ariaLabel}: ${text}` : undefined}
          // <label> đứng một mình sẽ che mất ngày đang chọn.
          aria-labelledby={labelId && !ariaLabel ? `${labelId} ${valueId}` : undefined}
          disabled={disabled}
          className={cn(controlClasses, "flex h-11 w-full items-center gap-2.5 px-3.5 text-left", !value && "text-ink-muted", field["aria-invalid"] && "border-danger", className)}
        >
          <CalendarIcon aria-hidden className="size-4.5 shrink-0 text-ink-muted" />
          <span id={valueId} className="min-w-0 flex-1 truncate">
            {text}
          </span>
          <ChevronDown aria-hidden className="size-4 shrink-0 text-ink-muted" />
        </button>
      }
    />
  );
}
