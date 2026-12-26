"use client";

import { CalendarDays, ChevronDown, ChevronLeft, ChevronRight, Search, Stethoscope } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { DoctorAvatar } from "@/components/domain/doctor-card";
import { slotTestId } from "@/components/domain/slot-grid";
import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DatePicker } from "@/components/ui/calendar";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import type { Slot, SlotStatus } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { addDays, formatDateLong, toDateStr } from "@/lib/format";
import { dayStatusLabels, sessionLabels, slotStatusLabels } from "@/lib/labels";
import { useDepartments, useDoctorsSchedule, useHospital, useToday, type DoctorScheduleItem } from "./queries";

export const fold = (text: string) =>
  text
    .toLocaleLowerCase("vi")
    .replaceAll("đ", "d")
    .normalize("NFD")
    .replace(/\p{M}/gu, "");

export const counterBookingPath = (doctorId: string, startsAt: string) =>
  `/le-tan/dat-ho?bac-si=${encodeURIComponent(doctorId)}&gio=${encodeURIComponent(startsAt)}`;

/** Có ca khám trong ngày; ngày nghỉ và ngày lễ thì không, kể cả khi máy chủ vẫn liệt kê ô giờ. */
export const isWorking = ({ day }: DoctorScheduleItem) => day.slots.length > 0 && !["no_shift", "leave", "holiday"].includes(day.status);

/** Khoảng ngày lễ tân đặt được, tính từ giờ máy chủ và chính sách đang áp dụng. */
export function useBookingWindow() {
  const hospital = useHospital();
  const live = useToday();
  const today = hospital.data ? toDateStr(hospital.data.server_now) : live;
  const ahead = hospital.data?.policies.book_ahead_days;
  return { today: live ?? today, max: today && ahead !== undefined ? addDays(today, ahead) : undefined, error: hospital.error, refetch: hospital.refetch };
}

export function DoctorsSchedule() {
  const { today, max, error, refetch } = useBookingWindow();
  const departments = useDepartments();
  const [picked, setPicked] = useState<string | null>(null);
  const [department, setDepartment] = useState("all");
  const [name, setName] = useState("");
  const [openId, setOpenId] = useState<string | null>(null);
  const date = picked ?? today;
  const schedule = useDoctorsSchedule(date, department === "all" ? null : department);
  const items = (schedule.data?.items ?? []).filter(({ doctor }) => fold(doctor.display_name).includes(fold(name.trim())));
  const working = items.filter(isWorking);
  const off = items.filter((item) => !isWorking(item));
  const isPastDay = date !== null && today !== null && date < today;
  const failure = schedule.isLoadingError ? schedule.error : date === null ? error : null;

  return (
    <>
      <PageHeader title="Lịch bác sĩ" icon={Stethoscope} tone="teal" description={date ? `${formatDateLong(date)}${date === today ? " · Hôm nay" : ""}` : "Đang tải"} />
      <div className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-[auto_minmax(0,1fr)_minmax(0,1fr)]">
        <div className="flex gap-2 sm:max-xl:col-span-2">
          <Button variant="secondary" size="icon" className="size-11 lg:size-11" aria-label="Ngày trước" disabled={!date} onClick={() => date && setPicked(addDays(date, -1))}>
            <ChevronLeft aria-hidden />
          </Button>
          <DatePicker aria-label="Ngày xem lịch" className="min-w-0 max-sm:gap-2 max-sm:px-3 max-sm:text-sm xl:w-60" value={date} today={today ?? ""} max={max} onChange={setPicked} disabled={!today} />
          <Button variant="secondary" size="icon" className="size-11 lg:size-11" aria-label="Ngày sau" disabled={!date || (max !== undefined && date >= max)} onClick={() => date && setPicked(addDays(date, 1))}>
            <ChevronRight aria-hidden />
          </Button>
          <Button variant="ghost" className="h-11 max-sm:hidden lg:h-11" disabled={!picked || picked === today} onClick={() => setPicked(null)}>
            Hôm nay
          </Button>
        </div>
        <Select
          aria-label="Chuyên khoa"
          value={department}
          onValueChange={setDepartment}
          options={[{ value: "all", label: "Tất cả chuyên khoa" }, ...(departments.data?.items ?? []).map((item) => ({ value: item.id, label: item.name }))]}
        />
        <Input aria-label="Lọc theo tên bác sĩ" icon={<Search />} placeholder="Lọc theo tên bác sĩ" value={name} onChange={(event) => setName(event.target.value)} />
      </div>
      <StripLegend className="mt-5" />

      <div className={cn("mt-4 transition-opacity", schedule.isPlaceholderData && "opacity-60")}>
        {failure ? (
          <ErrorState error={failure} onRetry={() => void (schedule.isLoadingError ? schedule.refetch() : refetch())} className="rounded-16 border border-line bg-surface" />
        ) : schedule.isPending ? (
          <LoadingRegion className="flex flex-col gap-3">
            {[0, 1, 2, 3, 4].map((index) => (
              <Skeleton key={index} className="h-24 rounded-16" />
            ))}
          </LoadingRegion>
        ) : items.length === 0 ? (
          <EmptyState icon={CalendarDays} title="Không có bác sĩ phù hợp" description="Thử bỏ bớt bộ lọc." className="rounded-16 border border-line bg-surface" />
        ) : (
          <>
            {working.length > 0 && (
              <ul className="flex flex-col gap-3">
                {working.map((item) => (
                  <li key={item.doctor.id}>
                    <DoctorDay item={item} open={openId === item.doctor.id} onToggle={() => setOpenId((current) => (current === item.doctor.id ? null : item.doctor.id))} />
                  </li>
                ))}
              </ul>
            )}
            {off.length > 0 && (
              <section className="mt-6" aria-label={isPastDay ? "Ngày đã qua" : "Bác sĩ không khám"}>
                <h2 className="mb-3 text-sm font-semibold text-ink-muted">{isPastDay ? "Ngày này đã qua" : "Không khám ngày này"} ({off.length})</h2>
                <ul className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 xl:grid-cols-3">
                  {off.map(({ doctor, day }) => (
                    <li key={doctor.id} className="flex items-center gap-3 rounded-md border border-line bg-surface px-3.5 py-3">
                      <DoctorAvatar doctor={doctor} size="sm" className="grayscale" />
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-sm font-medium">{doctor.display_name}</span>
                        <span className="block truncate text-13 text-ink-muted">{doctor.department.name}</span>
                      </span>
                      <Badge tone={day.status === "leave" || day.status === "holiday" ? "warning" : "neutral"} size="sm">
                        {day.note ?? dayStatusLabels[day.status]}
                      </Badge>
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </>
        )}
      </div>
    </>
  );
}

/* Bốn trạng thái khác nhau cả về màu lẫn kiểu tô, không chỉ dựa vào màu. */
const stripStyles: Record<SlotStatus, string> = {
  available: "border border-teal-500 bg-teal-100",
  booked: "bg-primary-600",
  held: "bg-[repeating-linear-gradient(45deg,var(--warning)_0_2px,var(--warning-bg)_2px_5px)]",
  past: "border border-line bg-muted",
};

export function StripLegend({ className }: { className?: string }) {
  return (
    <ul className={cn("flex flex-wrap gap-x-5 gap-y-2 text-13 text-ink-muted", className)}>
      {(["available", "booked", "held", "past"] as const).map((status) => (
        <li key={status} className="flex items-center gap-2">
          <span aria-hidden className={cn("h-4 w-2.5 rounded-[3px]", stripStyles[status])} />
          {slotStatusLabels[status]}
        </li>
      ))}
    </ul>
  );
}

function DoctorDay({ item: { doctor, day, booked_count: booked }, open, onToggle }: { item: DoctorScheduleItem; open: boolean; onToggle: () => void }) {
  const panelId = `lich-${doctor.id}`;
  const sessions = (["morning", "afternoon"] as const).map((session) => ({ session, slots: day.slots.filter((slot) => slot.session === session) }));
  return (
    <article className={cn("rounded-16 border bg-surface shadow-xs transition-[border-color,box-shadow] duration-(--duration-card) ease-out hover:shadow-md", open ? "border-primary-400" : "border-line")}>
      <button type="button" aria-expanded={open} aria-controls={panelId} onClick={onToggle} className="grid w-full items-center gap-x-5 gap-y-3 rounded-16 p-4 text-left md:grid-cols-[15rem_minmax(0,1fr)_auto]">
        <span className="flex min-w-0 items-center gap-3">
          <DoctorAvatar doctor={doctor} size="md" />
          <span className="min-w-0">
            <span className="block truncate font-semibold">{doctor.display_name}</span>
            <span className="block truncate text-13 text-ink-muted">
              {doctor.department.name} · {doctor.room}
            </span>
          </span>
        </span>
        <span className="flex min-w-0 gap-4">
          {sessions.map(({ session, slots }) => (
            <span key={session} className="min-w-0 flex-1">
              <span className="mb-1 block text-xs text-ink-muted">
                {sessionLabels[session]}
                {slots.length > 0 && ` · ${slots[0]?.time}–${slots.at(-1)?.time}`}
              </span>
              {slots.length > 0 ? (
                <span aria-hidden className="flex gap-0.5">
                  {slots.map((slot) => (
                    <span key={slot.starts_at} title={`${slot.time} · ${slotStatusLabels[slot.status]}`} className={cn("h-7 min-w-0 flex-1 rounded-[3px]", stripStyles[slot.status])} />
                  ))}
                </span>
              ) : (
                <span className="flex h-7 items-center text-13 text-ink-muted">Không có ca</span>
              )}
            </span>
          ))}
        </span>
        <span className="flex items-center justify-between gap-4 md:justify-end">
          <span className="text-sm md:w-24 md:text-right">
            <span className={cn("block font-semibold tabular-nums", day.available_count > 0 ? "text-teal-700" : "text-ink-muted")}>{day.available_count > 0 ? `${day.available_count} giờ trống` : day.status === "past" ? "Hết giờ khám" : "Kín lịch"}</span>
            <span className="block text-13 text-ink-muted tabular-nums">{booked} đã đặt</span>
          </span>
          <ChevronDown aria-hidden className={cn("size-5 text-ink-muted transition-transform", open && "rotate-180")} />
        </span>
      </button>
      {open && (
        <div id={panelId} className="animate-fade-in border-t border-line p-4">
          <p className="mb-3 text-sm text-ink-muted">{day.available_count > 0 ? "Bấm một giờ còn trống để đặt lịch hộ." : "Không còn giờ trống để đặt."}</p>
          <SlotLinks doctorId={doctor.id} slots={day.slots} />
        </div>
      )}
    </article>
  );
}

function SlotLinks({ doctorId, slots }: { doctorId: string; slots: readonly Slot[] }) {
  return (
    <ul className="grid grid-cols-[repeat(auto-fill,minmax(4.75rem,1fr))] gap-2">
      {slots.map((slot) => (
        <li key={slot.starts_at}>
          {slot.status === "available" ? (
            <Link
              data-testid={slotTestId(slot.time)}
              href={counterBookingPath(doctorId, slot.starts_at)}
              aria-label={`Đặt lịch hộ lúc ${slot.time}`}
              className="flex h-11 items-center justify-center rounded-8 border border-line bg-surface text-sm font-medium tabular-nums transition-colors hover:border-primary-600 hover:bg-primary-50 hover:text-primary-700 lg:h-9"
            >
              {slot.time}
            </Link>
          ) : (
            <span title={slotStatusLabels[slot.status]} className="flex h-11 items-center justify-center rounded-8 bg-muted text-sm text-ink-muted tabular-nums line-through lg:h-9">
              {slot.time}
              <span className="sr-only">, {slotStatusLabels[slot.status].toLocaleLowerCase("vi")}</span>
            </span>
          )}
        </li>
      ))}
    </ul>
  );
}
