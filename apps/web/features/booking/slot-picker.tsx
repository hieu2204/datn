"use client";

import { CalendarX2, ChevronRight } from "lucide-react";
import { useState } from "react";
import { addDays, formatDate, formatDateLong, formatDayMonth, toDateStr } from "@/lib/format";
import { dayStatusLabels } from "@/lib/labels";
import { DayPicker } from "@/components/domain/day-picker";
import { SlotGrid, SlotLegend } from "@/components/domain/slot-grid";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { mergeSlots, useDoctorSlots, useHospital, weekOf, WINDOW_DAYS } from "./queries";

export interface PickedSlot {
  doctorId: string;
  startsAt: string;
}

interface SlotPickerProps {
  /** Một bác sĩ, hoặc mọi bác sĩ của khoa khi chọn "Bác sĩ nào cũng được". */
  doctorIds: readonly string[];
  /** Ngày đang chọn `YYYY-MM-DD`; null thì tự lấy ngày gần nhất còn giờ. */
  date: string | null;
  onDateChange: (date: string) => void;
  /** `starts_at` đang chọn hoặc đang giữ. */
  value: string | null;
  /** `starts_at` đang chờ máy chủ giữ. */
  pending: string | null;
  onSelect: (slot: PickedSlot) => void;
}

export function SlotPicker({ doctorIds, date, onDateChange, value, pending, onSelect }: SlotPickerProps) {
  const hospital = useHospital();
  // Người dùng bấm mũi tên thì theo tuần đó, nếu không thì theo ngày đang chọn.
  const [browsedWeek, setBrowsedWeek] = useState<number | null>(null);
  const firstWeek = useDoctorSlots(doctorIds, null);
  const firstDays = mergeSlots(firstWeek.data).days;
  const today = firstDays[0]?.date ?? null;
  const week = browsedWeek ?? (today && date ? weekOf(today, date) : 0);
  const from = today && week > 0 ? addDays(today, week * WINDOW_DAYS) : null;
  const laterWeek = useDoctorSlots(from ? doctorIds : [], from);
  const view = from ? laterWeek : firstWeek;

  if (view.error) return <ErrorState error={view.error} onRetry={view.refetch} retrying={view.isFetching} />;

  const { days, doctorOf } = from ? mergeSlots(view.data) : { days: firstDays, doctorOf: mergeSlots(firstWeek.data).doctorOf };
  const loading = view.isPending && days.length === 0;
  const bookUntil = firstWeek.data[0]?.book_until ?? null;
  const firstOpen = days.find(({ status }) => status === "open");
  const activeDay = days.find((day) => day.date === date) ?? firstOpen;
  const lastDate = today && addDays(today, (week + 1) * WINDOW_DAYS - 1);
  const canGoNext = Boolean(lastDate && bookUntil && lastDate < bookUntil);
  const move = (step: number) => setBrowsedWeek(Math.max(0, week + step));

  return (
    <div className="flex flex-col gap-5">
      <DayPicker
        days={days}
        value={activeDay?.date ?? null}
        loading={loading}
        onChange={onDateChange}
        onPrevious={() => move(-1)}
        onNext={() => move(1)}
        canGoPrevious={week > 0}
        canGoNext={canGoNext}
        calendar={
          today && bookUntil
            ? {
                today,
                max: bookUntil,
                onPick: (picked) => {
                  setBrowsedWeek(null);
                  onDateChange(picked);
                },
              }
            : undefined
        }
      />
      {bookUntil && (
        <p className="-mt-1 text-13 text-ink-muted">
          {hospital ? `Đặt trước tối đa ${hospital.policies.book_ahead_days} ngày (đến ${formatDate(bookUntil)}).` : `Nhận đặt lịch đến ${formatDate(bookUntil)}.`}{" "}
          Giờ trống tự cập nhật mỗi 30 giây.
        </p>
      )}
      {loading ? (
        <LoadingRegion label="Đang tải giờ trống" className="flex flex-col gap-4">
          <Skeleton className="h-6 w-28" />
          <div className="grid grid-cols-3 gap-2.5 sm:grid-cols-4 lg:grid-cols-6">
            {Array.from({ length: 12 }, (_, index) => (
              <Skeleton key={index} className="h-12 rounded-md lg:h-11" />
            ))}
          </div>
        </LoadingRegion>
      ) : activeDay && activeDay.status === "open" ? (
        // key: đổi ngày thì lưới giờ hiện lại nhẹ nhàng thay vì nhảy chữ.
        <div key={activeDay.date} className="flex animate-fade-in flex-col gap-6">
          <p className="sr-only" role="status">
            {`${formatDateLong(activeDay.date)}, còn ${activeDay.available_count} giờ trống`}
          </p>
          <SlotGrid
            slots={activeDay.slots}
            value={value}
            pending={pending}
            onSelect={(slot) => {
              const doctorId = doctorOf(slot.starts_at);
              if (doctorId) onSelect({ doctorId, startsAt: slot.starts_at });
            }}
          />
          <SlotLegend />
        </div>
      ) : activeDay ? (
        <Alert
          tone="warning"
          title={`${formatDateLong(activeDay.date)}: ${(activeDay.note ?? dayStatusLabels[activeDay.status]).toLocaleLowerCase("vi")}`}
          action={
            firstOpen && (
              <Button size="sm" variant="secondary" onClick={() => onDateChange(firstOpen.date)}>
                Xem {formatDayMonth(firstOpen.date)}
              </Button>
            )
          }
        >
          Ngày này không nhận đặt lịch. Hãy chọn ngày khác.
        </Alert>
      ) : (
        <EmptyState
          icon={CalendarX2}
          title="Không còn giờ trống"
          description={days.length > 0 ? `Từ ${formatDayMonth(days[0]?.date ?? "")} đến ${formatDate(days.at(-1)?.date ?? "")} chưa có giờ nào nhận đặt.` : undefined}
          className="py-8"
          action={
            canGoNext && (
              <Button onClick={() => move(1)}>
                Xem các ngày sau
                <ChevronRight aria-hidden />
              </Button>
            )
          }
        />
      )}
    </div>
  );
}

export const dateOf = (startsAt: string) => toDateStr(startsAt);
