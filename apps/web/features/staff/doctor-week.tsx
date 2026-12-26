"use client";

import { CalendarRange, ChevronLeft, ChevronRight, Coffee } from "lucide-react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { StatusBadge } from "@/components/domain/status-badge";
import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { InfoList } from "@/components/ui/info-list";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/states";
import { api, type ApiResponse } from "@/lib/api/client";
import type { AppointmentStatus, StaffAppointment } from "@/lib/api/types";
import { useServerNow } from "@/lib/clock";
import { cn } from "@/lib/cn";
import { addDays, formatDate, formatDateLong, formatDayMonth, formatTime, formatTimeRange, formatWeekdayNumber, toDateStr } from "@/lib/format";
import { appointmentStatusLabels, channelLabels, dayStatusLabels } from "@/lib/labels";
import { personFacts } from "./cells";
import { STAFF_KEY } from "./queries";

type WeekDay = ApiResponse<"get", "/staff/my-week">["days"][number];

/* Lưới giờ: 07:00 đến 17:00, mỗi giờ 88px để một ca 15 phút đủ chỗ cho một dòng chữ. */
const START_HOUR = 7;
const END_HOUR = 17;
const HOUR_PX = 88;

function minutesOfDay(iso: string | number): number {
  const [hour = 0, minute = 0] = formatTime(iso).split(":").map(Number);
  return hour * 60 + minute;
}

const offset = (iso: string | number) => ((minutesOfDay(iso) - START_HOUR * 60) / 60) * HOUR_PX;

const blockStyles: Record<AppointmentStatus, string> = {
  confirmed: "border-l-primary-600 bg-primary-50 text-primary-700",
  checked_in: "border-l-teal-600 bg-teal-50 text-teal-700",
  in_progress: "border-l-warning bg-warning-bg text-warning",
  completed: "border-l-success bg-success-bg text-success",
  no_show: "border-l-line-strong bg-muted text-ink-muted line-through",
  cancelled: "border-l-danger bg-danger-bg text-danger line-through",
};

const isOff = (day: WeekDay) => ["no_shift", "leave", "holiday"].includes(day.status);

export function DoctorWeek() {
  const [from, setFrom] = useState<string | null>(null);
  const [opened, setOpened] = useState<StaffAppointment | null>(null);
  const week = useQuery({
    queryKey: [...STAFF_KEY, "my-week", from],
    queryFn: ({ signal }) => api.get("/staff/my-week", { query: { from }, signal }),
    placeholderData: keepPreviousData,
  });
  const data = week.data;
  const total = data?.days.reduce((sum, day) => sum + day.appointments.filter(({ status }) => status !== "cancelled").length, 0);

  return (
    <>
      <PageHeader
        title="Lịch tuần"
        icon={CalendarRange}
        tone="teal"
        description={data ? `${formatDayMonth(data.from)} – ${formatDate(data.to)} · ${total} lịch hẹn, không tính lịch đã hủy` : "Đang tải lịch tuần"}
        actions={
          data && (
            <>
              <Button variant="ghost" disabled={from === null} onClick={() => setFrom(null)}>
                Tuần này
              </Button>
              <Button variant="secondary" size="icon" aria-label="Tuần trước" onClick={() => setFrom(addDays(data.from, -7))}>
                <ChevronLeft aria-hidden />
              </Button>
              <Button variant="secondary" size="icon" aria-label="Tuần sau" onClick={() => setFrom(addDays(data.from, 7))}>
                <ChevronRight aria-hidden />
              </Button>
            </>
          )
        }
      />
      {week.isLoadingError ? (
        <ErrorState error={week.error} onRetry={() => void week.refetch()} retrying={week.isFetching} className="mt-6 rounded-16 border border-line bg-surface" />
      ) : !data ? (
        <LoadingRegion className="mt-6">
          <Skeleton className="h-[36rem] rounded-16" />
        </LoadingRegion>
      ) : (
        <div className={cn("mt-6 transition-opacity", week.isPlaceholderData && "opacity-60")}>
          <TimeGrid days={data.days} onOpen={setOpened} />
          <DayList days={data.days} onOpen={setOpened} />
        </div>
      )}
      <Dialog open={opened !== null} onOpenChange={(open) => !open && setOpened(null)} title={opened?.patient.full_name ?? ""} description={opened && `${personFacts(opened.patient)} · ${opened.code}`}>
        {opened && (
          <>
            <StatusBadge status={opened.status} className="mb-4" />
            <InfoList
              items={[
                { label: "Ngày", value: formatDateLong(opened.starts_at) },
                { label: "Giờ", value: formatTimeRange(opened.starts_at, opened.ends_at) },
                { label: "Lý do khám", value: opened.reason ?? "Bệnh nhân không ghi" },
                { label: "Ghi chú sau khám", value: opened.doctor_note },
                { label: "BHYT", value: opened.use_bhyt ? (opened.patient.bhyt_masked ?? "Có dùng") : "Không dùng" },
                { label: "Điện thoại", value: opened.patient.phone_masked },
                { label: "Kênh đặt", value: channelLabels[opened.channel] },
              ]}
            />
          </>
        )}
      </Dialog>
    </>
  );
}

const blockLabel = (item: StaffAppointment) => `${formatTime(item.starts_at)} ${item.patient.full_name}, ${appointmentStatusLabels[item.status].toLocaleLowerCase("vi")}`;

/** Lưới bảy cột theo giờ, từ 1024px. */
function TimeGrid({ days, onOpen }: { days: readonly WeekDay[]; onOpen: (appointment: StaffAppointment) => void }) {
  const now = useServerNow();
  const today = now === null ? null : toDateStr(now);
  const hours = Array.from({ length: END_HOUR - START_HOUR + 1 }, (_, index) => START_HOUR + index);
  const height = (END_HOUR - START_HOUR) * HOUR_PX;
  const columns = "grid grid-cols-[3.5rem_repeat(7,minmax(0,1fr))]";
  return (
    <div className="hidden overflow-hidden rounded-16 border border-line bg-surface shadow-xs lg:block">
      <div className={cn(columns, "border-b border-line bg-muted")}>
        <span />
        {days.map((day) => (
          <div key={day.date} className={cn("border-l border-line px-2 py-3 text-center", day.date === today && "bg-primary-50")}>
            <p className="text-13 text-ink-muted">{formatWeekdayNumber(day.weekday)}</p>
            <p className={cn("mx-auto mt-0.5 w-fit rounded-full px-2.5 font-semibold tabular-nums", day.date === today && "bg-primary-600 text-on-primary")}>{formatDayMonth(day.date)}</p>
          </div>
        ))}
      </div>
      <div className={cn(columns, "py-3")}>
        <div aria-hidden className="relative" style={{ height }}>
          {hours.map((hour) => (
            <span key={hour} className="absolute right-2 -translate-y-1/2 text-xs text-ink-muted tabular-nums" style={{ top: (hour - START_HOUR) * HOUR_PX }}>
              {String(hour).padStart(2, "0")}:00
            </span>
          ))}
        </div>
        {days.map((day) => (
          <div key={day.date} role="group" aria-label={`${formatDateLong(day.date)}, ${day.appointments.length} lịch hẹn`} className={cn("relative border-l border-line", isOff(day) && "bg-[repeating-linear-gradient(135deg,var(--bg-muted)_0_6px,transparent_6px_12px)]")} style={{ height }}>
            {hours.map((hour) => (
              <span key={hour} aria-hidden className="absolute inset-x-0 border-t border-line" style={{ top: (hour - START_HOUR) * HOUR_PX }} />
            ))}
            {isOff(day) && (
              <p className="absolute inset-x-1 top-1/3 rounded-8 bg-surface px-1 py-2 text-center text-13 font-medium text-ink-muted">{day.note ?? dayStatusLabels[day.status]}</p>
            )}
            {day.appointments.map((item) => (
              <button
                key={item.code}
                type="button"
                aria-label={blockLabel(item)}
                title={blockLabel(item)}
                onClick={() => onOpen(item)}
                style={{ top: offset(item.starts_at) + 1, height: ((minutesOfDay(item.ends_at) - minutesOfDay(item.starts_at)) / 60) * HOUR_PX - 2 }}
                className={cn("absolute inset-x-1 truncate rounded-[4px] border-l-3 px-1.5 text-left text-xs font-medium transition-shadow hover:z-10 hover:shadow-md", blockStyles[item.status])}
              >
                <span className="tabular-nums">{formatTime(item.starts_at)}</span> {item.patient.full_name}
              </button>
            ))}
            {day.date === today && now !== null && offset(now) >= 0 && offset(now) <= height && (
              <span aria-hidden className="pointer-events-none absolute inset-x-0 z-10 border-t-2 border-danger before:absolute before:-top-[5px] before:-left-1 before:size-2 before:rounded-full before:bg-danger" style={{ top: offset(now) }} />
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

/** Bản danh sách cho màn hẹp. */
function DayList({ days, onOpen }: { days: readonly WeekDay[]; onOpen: (appointment: StaffAppointment) => void }) {
  return (
    <ul className="flex flex-col gap-4 lg:hidden">
      {days.map((day) => (
        <li key={day.date} className="overflow-hidden rounded-16 border border-line bg-surface shadow-xs">
          <h2 className="flex items-center justify-between gap-3 bg-muted px-4 py-3 font-semibold">
            {formatDateLong(day.date)}
            {isOff(day) ? <Badge tone="outline">{day.note ?? dayStatusLabels[day.status]}</Badge> : <span className="text-sm font-medium text-ink-muted">{day.appointments.length} lịch</span>}
          </h2>
          {day.appointments.length === 0 ? (
            <p className="flex items-center gap-2.5 px-4 py-3.5 text-sm text-ink-muted">
              <Coffee aria-hidden className="size-4" />
              Không có lịch hẹn
            </p>
          ) : (
            <ul className="divide-y divide-line">
              {day.appointments.map((item) => (
                <li key={item.code}>
                  <button type="button" onClick={() => onOpen(item)} className="flex min-h-14 w-full items-center gap-3 px-4 py-2.5 text-left hover:bg-subtle focus-visible:-outline-offset-2">
                    <span className="font-semibold tabular-nums">{formatTime(item.starts_at)}</span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate font-medium">{item.patient.full_name}</span>
                      <span className="block truncate text-13 text-ink-muted">{item.reason ?? "Không ghi lý do"}</span>
                    </span>
                    <StatusBadge status={item.status} />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </li>
      ))}
    </ul>
  );
}
