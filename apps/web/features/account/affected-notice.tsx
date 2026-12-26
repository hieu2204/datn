"use client";

import { CalendarClock, Phone, UsersRound } from "lucide-react";
import Link from "next/link";
import type { Appointment, Schema } from "@/lib/api/types";
import { formatDateLong, formatTime } from "@/lib/format";
import { HOTLINE, telHref } from "@/lib/site";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { useHospital } from "@/features/booking/queries";
import { appointmentPath, useBlockedText } from "./appointment-actions";
import { CancelAppointment } from "./cancel-dialog";

const causes: Record<Schema<"ActionReason">, string> = {
  doctor_leave: "Bác sĩ nghỉ vào giờ bạn đã hẹn.",
  holiday: "Bệnh viện nghỉ vào ngày bạn đã hẹn.",
  shift_removed: "Bác sĩ không còn khám vào giờ bạn đã hẹn.",
  doctor_inactive: "Bác sĩ đã ngừng nhận khám.",
};

/** Lịch bệnh viện không giữ được như đã hẹn. Lịch bình thường thì không hiện gì. */
export function AffectedNotice({ appointment, named = false, choosing = false, className }: { appointment: Appointment; /** Nói rõ là lịch nào, khi quanh đó không có thẻ lịch. */ named?: boolean; /** Đang ở trang chọn giờ mới: chỉ giải thích, không có nút. */ choosing?: boolean; className?: string }) {
  const minHours = useHospital()?.policies.change_cancel_min_hours;
  const blockedText = useBlockedText();
  const { code, doctor, starts_at: startsAt, needs_action_reason: reason, can_reschedule: canReschedule, can_cancel: canCancel } = appointment;
  if (!reason) return null;
  const left = reason === "doctor_inactive";
  const blocked = !canReschedule && !left ? blockedText(appointment) : null;

  const actions = (
    <>
      {canReschedule ? (
        <Button asChild>
          <Link href={`${appointmentPath(code)}/doi-lich`} data-testid="affected-pick-time">
            <CalendarClock aria-hidden />
            Chọn giờ khác
          </Link>
        </Button>
      ) : left ? (
        <Button asChild>
          <Link href={`/dat-lich?khoa=${doctor.department.id}`} data-testid="affected-other-doctor">
            <UsersRound aria-hidden />
            Đặt bác sĩ khác
          </Link>
        </Button>
      ) : (
        <Button asChild>
          <a href={telHref(HOTLINE)}>
            <Phone aria-hidden />
            Gọi {HOTLINE}
          </a>
        </Button>
      )}
      {canCancel && <CancelAppointment appointment={appointment} variant="secondary" />}
    </>
  );
  return (
    <Alert tone="warning" title={left ? "Bạn cần đặt bác sĩ khác" : "Lịch khám này cần đổi giờ"} className={className} data-testid="appointment-affected" action={choosing ? undefined : actions}>
      {named && (
        <p className="font-medium">
          {doctor.display_name}, {formatTime(startsAt)} {formatDateLong(startsAt)}
        </p>
      )}
      <p>
        {causes[reason]} {left ? "Hãy đặt bác sĩ khác cùng khoa và hủy lịch này." : choosing ? "Hãy chọn một giờ khác bên dưới." : "Hãy chọn giờ khác."} Xin lỗi vì sự bất tiện này.
      </p>
      {blocked && <p className="mt-1">{blocked}</p>}
      {!blocked && (
        <p className="mt-1">
          {left ? "Bạn hủy lúc nào cũng được" : "Lần đổi này không tính vào số lần đổi. Bạn đổi hoặc hủy lúc nào cũng được"}
          {minHours ? `, không cần trước giờ khám ${minHours} tiếng.` : "."}
        </p>
      )}
    </Alert>
  );
}
