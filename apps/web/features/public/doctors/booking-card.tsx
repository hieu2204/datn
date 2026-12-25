"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { CalendarX, Clock } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { api } from "@/lib/api/client";
import { addDays, formatDateLong, formatMoney, formatTime, toDateStr } from "@/lib/format";
import type { DoctorDetail } from "@/lib/api/types";
import { DayPicker } from "@/components/domain/day-picker";
import { bookingPath } from "@/components/domain/doctor-card";
import { SlotGrid } from "@/components/domain/slot-grid";
import { Button } from "@/components/ui/button";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/states";

const WINDOW_DAYS = 4;
const REFRESH_MS = 30_000;

interface BookingCardProps {
  doctor: Pick<DoctorDetail, "id" | "name" | "fee" | "next_slots_date">;
  /** Số giờ phải hủy trước, lấy từ chính sách; null khi chưa đọc được. */
  cancelHours: number | null;
}

/** Chọn ngày, giờ ngay ở hồ sơ rồi chuyển sang luồng đặt lịch. Chưa giữ chỗ ở bước này. */
export function BookingCard({ doctor, cancelHours }: BookingCardProps) {
  const [from, setFrom] = useState(doctor.next_slots_date);
  const [pickedDate, setPickedDate] = useState<string | null>(null);
  const [startsAt, setStartsAt] = useState<string | null>(null);

  const { data, error, isPending, isLoadingError, isFetching, isPlaceholderData, refetch } = useQuery({
    queryKey: ["doctors", doctor.id, "slots", from, WINDOW_DAYS],
    queryFn: ({ signal }) =>
      api.get("/doctors/{doctor_id}/slots", {
        params: { doctor_id: doctor.id },
        query: from ? { from, to: addDays(from, WINDOW_DAYS - 1) } : {},
        signal,
      }),
    staleTime: 10_000,
    refetchInterval: REFRESH_MS,
    placeholderData: keepPreviousData,
  });

  const days = data?.days.slice(0, WINDOW_DAYS) ?? [];
  const day = days.find(({ date }) => date === pickedDate && !isPlaceholderData) ?? days.find(({ status }) => status === "open");
  // Giờ đang chọn có thể vừa bị người khác lấy ở lần làm mới gần nhất.
  const chosen = day?.slots.find((slot) => slot.starts_at === startsAt && (slot.status === "available" || slot.held_by_me));
  const today = data && toDateStr(data.server_now);
  const first = days[0]?.date;

  function show(date: string, pick: string | null = null) {
    setFrom(date);
    setPickedDate(pick);
    setStartsAt(null);
  }

  return (
    <section aria-labelledby="dat-lich-title" className="rounded-lg border border-line bg-surface p-5 shadow-md lg:p-6">
      <h2 id="dat-lich-title" className="mb-4 text-xl font-semibold">
        Đặt lịch với bác sĩ {doctor.name.split(" ").at(-1)}
      </h2>
      {isPending && (
        <LoadingRegion label="Đang tải giờ khám" className="flex flex-col gap-4">
          <Skeleton className="h-20 rounded-md" />
          <Skeleton className="h-48 rounded-md" />
        </LoadingRegion>
      )}
      {isLoadingError && <ErrorState error={error} retrying={isFetching} onRetry={() => void refetch()} className="py-6" />}
      {data && today && first && (
        <>
          <DayPicker
            title="Ngày khám"
            days={days}
            value={day?.date ?? null}
            showCount
            loading={isPlaceholderData}
            onChange={(date) => {
              setPickedDate(date);
              setStartsAt(null);
            }}
            onPrevious={() => show(addDays(first, -WINDOW_DAYS) < today ? today : addDays(first, -WINDOW_DAYS))}
            onNext={() => show(addDays(first, WINDOW_DAYS))}
            canGoPrevious={first > today}
            canGoNext={addDays(first, WINDOW_DAYS) <= data.book_until}
            calendar={{ today, max: data.book_until, onPick: (date) => show(date, date) }}
            // Thẻ hẹp: bỏ dòng khoảng ngày, bốn ô bên dưới đã ghi rõ ngày.
            className="[&_h2]:text-sm [&_h2]:font-medium [&_h2]:text-ink-muted [&_span[aria-live]]:hidden max-sm:[&_button[data-status]]:min-w-20"
          />
          {isPlaceholderData ? (
            <Skeleton className="mt-5 h-48 rounded-md" />
          ) : day ? (
            <SlotGrid size="compact" slots={day.slots} value={chosen?.starts_at ?? null} onSelect={(slot) => setStartsAt(slot.starts_at)} className="mt-5" />
          ) : (
            <p className="mt-5 flex items-center gap-3 rounded-md bg-muted p-4 text-sm text-ink-muted">
              <CalendarX aria-hidden className="size-5 shrink-0" />
              Bác sĩ không nhận lịch trong các ngày này. Bấm mũi tên để xem ngày khác.
            </p>
          )}
          <div aria-live="polite">
            {chosen && (
              <p className="mt-5 flex items-center gap-2.5 rounded-md bg-primary-50 px-4 py-3 text-sm font-medium text-primary-700">
                <Clock aria-hidden className="size-4.5 shrink-0" />
                Đã chọn {formatTime(chosen.starts_at)} · {formatDateLong(chosen.starts_at)}
              </p>
            )}
          </div>
          {chosen ? (
            <Button asChild size="lg" fullWidth className="mt-4">
              <Link href={bookingPath(doctor.id, chosen.starts_at)}>Tiếp tục đặt lịch</Link>
            </Button>
          ) : (
            <Button size="lg" fullWidth disabled className="mt-5">
              Chọn giờ để tiếp tục
            </Button>
          )}
        </>
      )}
      <p className="mt-4 text-13 text-ink-muted">
        Phí khám {formatMoney(doctor.fee)}, thanh toán tại quầy.{cancelHours !== null && ` Hủy miễn phí trước giờ khám ${cancelHours} tiếng.`}
      </p>
    </section>
  );
}
