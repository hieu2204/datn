"use client";

import { Armchair, Clock, Hourglass, QrCode, Stethoscope, UserRound } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { DoctorPhoto } from "@/components/domain/doctor-photo";
import { StatCard } from "@/components/domain/stat-card";
import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ChipGroup } from "@/components/ui/chip";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import type { StaffAppointment } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { formatTime } from "@/lib/format";
import { QuickActions } from "./actions";
import { CancelVisit } from "./cancel-visit";
import { formatMinutes, personFacts, useMinutesSince } from "./cells";
import { useQueue, type QueueItem } from "./queries";

type View = "active" | "all";

const isActive = (item: QueueItem) => item.current !== null || item.waiting.length > 0;

export function Queue() {
  const queue = useQueue();
  const [view, setView] = useState<View>("active");
  const items = queue.data?.items ?? [];
  const active = items.filter(isActive);
  const shown = view === "active" ? active : items;
  const waiting = items.reduce((sum, item) => sum + item.waiting.length, 0);

  return (
    <>
      <PageHeader
        title="Hàng đợi"
        icon={Clock}
        tone="teal"
        description="Bệnh nhân đã check-in, xếp theo giờ hẹn rồi tới giờ đến"
        actions={
          <Button asChild>
            <Link href="/le-tan/check-in">
              <QrCode aria-hidden />
              Check-in
            </Link>
          </Button>
        }
      />
      {queue.isLoadingError ? (
        <ErrorState error={queue.error} onRetry={() => void queue.refetch()} retrying={queue.isFetching} className="mt-6 rounded-16 border border-line bg-surface" />
      ) : queue.isPending ? (
        <LoadingRegion label="Đang tải hàng đợi" className="mt-6">
          <Skeleton className="h-28 rounded-16" />
          <div className="mt-6 grid grid-cols-1 gap-5 md:grid-cols-2 2xl:grid-cols-3">
            {[0, 1, 2, 3].map((index) => (
              <Skeleton key={index} className="h-80 rounded-lg" />
            ))}
          </div>
        </LoadingRegion>
      ) : (
        <>
          <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4">
            <StatCard emphasis label="Đang đợi vào khám" value={waiting} hint={`Tại ${items.filter((item) => item.waiting.length > 0).length} phòng khám`} className="max-sm:col-span-2" />
            <StatCard label="Đang khám" value={items.filter((item) => item.current).length} hint={`Trên ${items.length} bác sĩ có lịch`} />
            <StatCard label="Chưa đến" value={items.reduce((sum, item) => sum + item.remaining_confirmed, 0)} hint="Đã xác nhận, chưa check-in" />
          </div>
          <ChipGroup<View>
            aria-label="Chọn phòng khám hiển thị"
            className="mt-6 mb-4"
            value={view}
            onValueChange={setView}
            options={[
              { value: "active", label: `Đang có người (${active.length})` },
              { value: "all", label: `Mọi bác sĩ có lịch (${items.length})` },
            ]}
          />
          {shown.length === 0 ? (
            <EmptyState
              icon={Armchair}
              title="Chưa có ai trong hàng đợi"
              description="Bệnh nhân hiện ở đây ngay sau khi check-in."
              className="rounded-16 border border-line bg-surface"
              action={
                <Button asChild variant="secondary">
                  <Link href="/le-tan/check-in">Mở trang check-in</Link>
                </Button>
              }
            />
          ) : (
            <ul className="grid grid-cols-1 items-start gap-5 md:grid-cols-2 2xl:grid-cols-3">
              {shown.map((item, index) => (
                <li key={item.doctor.id}>
                  <RoomCard item={item} priority={index < 2} />
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </>
  );
}

function RoomCard({ item: { doctor, current, waiting, remaining_confirmed: remaining }, priority }: { item: QueueItem; priority: boolean }) {
  return (
    <article className="overflow-hidden rounded-lg border border-line bg-surface shadow-xs transition-shadow duration-(--duration-card) ease-out hover:shadow-md">
      <header className="flex items-stretch gap-4 bg-subtle">
        <DoctorPhoto name={doctor.display_name} src={doctor.photo_url} sizes="6rem" priority={priority} className="w-24 rounded-br-2xl [&>span]:text-2xl" />
        <div className="min-w-0 flex-1 py-4 pr-4">
          <h2 className="font-semibold">{doctor.display_name}</h2>
          <p className="mt-0.5 text-13 text-ink-muted">
            {doctor.department.name} · {doctor.room}
          </p>
          <p className="mt-2.5 flex flex-wrap gap-1.5">
            <Badge tone={waiting.length > 0 ? "teal" : "outline"}>{waiting.length} đang đợi</Badge>
            <Badge tone="outline">{remaining} chưa đến</Badge>
          </p>
        </div>
      </header>

      <div className="p-4">
        <InRoom current={current} />
        {waiting.length === 0 ? (
          <p className="mt-4 text-sm text-ink-muted">Không còn ai đợi ở phòng này.</p>
        ) : (
          <ol className="mt-4 divide-y divide-line">
            {waiting.map((appointment, index) => (
              <WaitingRow key={appointment.code} appointment={appointment} position={index + 1} />
            ))}
          </ol>
        )}
      </div>
    </article>
  );
}

function InRoom({ current }: { current: StaffAppointment | null }) {
  const minutesSince = useMinutesSince();
  if (!current) {
    return (
      <p className="flex items-center gap-3 rounded-md border border-dashed border-line-strong px-4 py-3.5 text-sm text-ink-muted">
        <Stethoscope aria-hidden className="size-5" />
        Phòng khám đang trống
      </p>
    );
  }
  const minutes = minutesSince(current.started_at);
  return (
    <div className="flex items-center gap-3 rounded-md bg-warning-bg px-4 py-3">
      <span aria-hidden className="relative flex size-10 shrink-0 items-center justify-center rounded-full bg-surface text-warning">
        <span className="absolute inset-0 animate-ping rounded-full bg-warning/20 motion-reduce:hidden" />
        <UserRound className="relative size-5" />
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-xs font-semibold text-warning">Đang khám</p>
        <p className="truncate font-semibold">{current.patient.full_name}</p>
        <p className="text-13 text-ink-muted">
          Hẹn {formatTime(current.starts_at)}
          {minutes !== null && ` · đã khám ${formatMinutes(Math.max(0, minutes))}`}
        </p>
      </div>
    </div>
  );
}

const LONG_WAIT_MINUTES = 30;

function WaitingRow({ appointment, position }: { appointment: StaffAppointment; position: number }) {
  const waited = useMinutesSince()(appointment.checked_in_at);
  const long = waited !== null && waited >= LONG_WAIT_MINUTES;
  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-2.5 py-3 last:pb-0">
      <span className={cn("flex size-8 shrink-0 items-center justify-center rounded-full text-sm font-semibold tabular-nums", position === 1 ? "bg-teal-600 text-on-primary" : "bg-muted text-ink")}>
        <span className="sr-only">Thứ tự </span>
        {position}
      </span>
      <div className="min-w-0 flex-1">
        <p className="truncate font-medium">{appointment.patient.full_name}</p>
        <p className="text-13 text-ink-muted">
          Hẹn {formatTime(appointment.starts_at)} · {personFacts(appointment.patient)}
        </p>
        {waited !== null && (
          <p className={cn("mt-0.5 flex items-center gap-1.5 text-13", long ? "font-medium text-warning" : "text-ink-muted")}>
            {long ? <Hourglass aria-hidden className="size-3.5" /> : <Clock aria-hidden className="size-3.5" />}
            Đã đợi {formatMinutes(Math.max(0, waited))}
          </p>
        )}
      </div>
      <div className="flex flex-wrap gap-2 max-sm:w-full max-sm:pl-11 empty:hidden">
        <QuickActions appointment={appointment} />
        <CancelVisit appointment={appointment} />
      </div>
    </li>
  );
}
