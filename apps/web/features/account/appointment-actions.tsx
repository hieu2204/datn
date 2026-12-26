"use client";

import Link from "next/link";
import { ApiError } from "@/lib/api/client";
import { errorMessage } from "@/lib/errors";
import type { Appointment } from "@/lib/api/types";
import { bookingPath } from "@/components/domain/doctor-card";
import { Button } from "@/components/ui/button";
import { useHospital } from "@/features/booking/queries";
import { CancelAppointment } from "./cancel-dialog";
import { QrButton } from "./qr-button";

export const appointmentPath = (code: string) => `/tai-khoan/lich-hen/${code}`;

/** Các nút theo quyền API trả về; web không tự tính hạn đổi, hủy. */
export function AppointmentActions({ appointment, detailed = false }: { appointment: Appointment; detailed?: boolean }) {
  const { code, status, doctor, can_cancel: canCancel, can_reschedule: canReschedule, can_review: canReview } = appointment;
  const isOver = status === "completed" || status === "cancelled" || status === "no_show";
  // Lịch cần xử lý có nút riêng trong AffectedNotice.
  if (appointment.needs_action_reason) return null;
  return (
    <>
      {!detailed && <QrButton appointment={appointment} />}
      {canReschedule && (
        <Button asChild variant="secondary" className="max-sm:px-2">
          <Link href={`${appointmentPath(code)}/doi-lich`}>Đổi lịch</Link>
        </Button>
      )}
      {canCancel && <CancelAppointment appointment={appointment} variant={detailed ? "danger-outline" : "ghost"} />}
      {canReview && (
        <Button asChild>
          <Link href={`${appointmentPath(code)}/danh-gia`}>Đánh giá</Link>
        </Button>
      )}
      {isOver && (
        <Button asChild variant="secondary">
          <Link href={bookingPath(doctor.id)}>Đặt lại</Link>
        </Button>
      )}
    </>
  );
}

export function hasActions({ status, qr_token: qrToken, needs_action_reason: reason, can_cancel: canCancel, can_reschedule: canReschedule }: Appointment, detailed = false): boolean {
  if (reason) return false;
  return (!detailed && qrToken !== null) || canCancel || canReschedule || ["completed", "cancelled", "no_show"].includes(status);
}

/** Vì sao không đổi hoặc hủy được, theo mã lỗi API đính kèm; null khi không có gì chặn. */
export function useBlockedText() {
  const minHours = useHospital()?.policies.change_cancel_min_hours;
  return ({ blocked_reason: reason, status, max_reschedules: limit }: Appointment): string | null =>
    reason && status === "confirmed" ? errorMessage(new ApiError(reason, "", 409, { min_hours: minHours, limit })) : null;
}
