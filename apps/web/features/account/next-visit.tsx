"use client";

import { MapPin, QrCode } from "lucide-react";
import Link from "next/link";
import { useServerNow } from "@/lib/clock";
import { diffDays, formatDate, formatTime, formatWeekday } from "@/lib/format";
import type { Appointment } from "@/lib/api/types";
import { patientLabel } from "@/components/domain/appointment";
import { Button } from "@/components/ui/button";
import { appointmentPath } from "./appointment-actions";

function daysLeft(startsAt: string, now: number): string {
  const days = diffDays(now, startsAt);
  return days <= 0 ? "Hôm nay" : days === 1 ? "Ngày mai" : `Còn ${days} ngày`;
}

/** Thẻ xanh đậm của lịch hẹn gần nhất, ở trang chủ và trang tổng quan. */
export function NextVisitCard({ appointment, as: Heading = "h2" }: { appointment: Appointment; as?: "h2" | "h3" }) {
  const now = useServerNow();
  const { doctor, starts_at: startsAt, code } = appointment;
  const [day, month] = formatDate(startsAt).split("/");
  return (
    <section aria-label="Lịch hẹn sắp tới" className="relative isolate overflow-hidden rounded-lg bg-primary-700 text-on-dark shadow-lg dark:bg-primary-100">
      <div aria-hidden className="absolute -top-24 -right-16 -z-10 size-72 rounded-full bg-on-dark/8" />
      <div aria-hidden className="absolute right-32 -bottom-32 -z-10 size-56 rounded-full bg-on-dark/6" />
      <div className="flex items-center justify-between gap-4 px-5 pt-4 text-sm lg:px-7 lg:pt-6">
        <p className="font-medium">Lịch hẹn sắp tới</p>
        {now && <p className="rounded-full bg-on-dark/15 px-3 py-1 text-13 font-medium">{daysLeft(startsAt, now)}</p>}
      </div>
      <div className="flex flex-col gap-5 p-5 lg:flex-row lg:items-center lg:gap-7 lg:p-7 lg:pt-5">
        <div className="flex min-w-0 flex-1 items-center gap-4 lg:gap-5">
          <time dateTime={startsAt} className="flex w-20 shrink-0 flex-col items-center rounded-16 bg-on-dark py-2.5 text-primary-700 dark:text-primary-100">
            <span className="text-13 font-medium">{formatWeekday(startsAt, "long")}</span>
            <span className="text-3xl leading-9 font-bold tabular-nums">{day}</span>
            <span className="text-13 font-medium">Tháng {Number(month)}</span>
          </time>
          <div className="min-w-0">
            <Heading className="text-xl font-semibold">
              <Link href={appointmentPath(code)} className="rounded-sm underline-offset-4 hover:underline">
                {doctor.display_name}
              </Link>
            </Heading>
            <p className="mt-0.5 font-medium">
              {formatTime(startsAt)} · {doctor.department.name}
            </p>
            <p className="mt-1 flex items-center gap-1.5 text-sm text-on-dark-muted">
              <MapPin aria-hidden className="size-4 shrink-0" />
              {doctor.room}
            </p>
            <p className="mt-0.5 text-sm text-on-dark-muted">{patientLabel(appointment.patient)}</p>
          </div>
        </div>
        <div className="grid grid-cols-2 gap-2.5 lg:flex">
          <Button asChild variant="on-dark">
            <Link href={appointmentPath(code)}>
              <QrCode aria-hidden />
              Xem mã QR
            </Link>
          </Button>
          <Button asChild variant="on-dark-outline">
            <Link href={appointment.can_reschedule ? `${appointmentPath(code)}/doi-lich` : appointmentPath(code)}>{appointment.can_reschedule ? "Đổi lịch" : "Chi tiết"}</Link>
          </Button>
        </div>
      </div>
    </section>
  );
}
