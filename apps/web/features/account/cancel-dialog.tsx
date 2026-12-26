"use client";

import { useState } from "react";
import { api, isApiError } from "@/lib/api/client";
import type { Appointment } from "@/lib/api/types";
import { formatDateLong, formatTime } from "@/lib/format";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Textarea } from "@/components/ui/input";
import { toast } from "@/components/ui/toast";
import { useRefreshAppointments } from "./queries";

const MAX_REASON = 500;

/** Nút Hủy lịch kèm hộp xác nhận. Lỗi (quá hạn hủy, đã đổi trạng thái) hiện ngay trong hộp. */
export function CancelAppointment({ appointment, variant = "ghost" }: { appointment: Appointment; variant?: "ghost" | "secondary" | "danger-outline" }) {
  const [reason, setReason] = useState("");
  const refresh = useRefreshAppointments();
  const { code, doctor, starts_at: startsAt } = appointment;

  async function cancel() {
    try {
      await api.post("/appointments/{code}/cancel", { params: { code }, body: { reason: reason.trim() || null } });
    } catch (error) {
      if (isApiError(error, "INVALID_STATE", "TOO_LATE")) void refresh();
      throw error;
    }
    toast.success("Đã hủy lịch hẹn", { description: `${code} · ${formatTime(startsAt)}, ${formatDateLong(startsAt)}` });
    void refresh();
  }

  return (
    <ConfirmDialog
      trigger={
        <Button variant={variant} className="max-sm:px-2">
          Hủy lịch
        </Button>
      }
      title="Hủy lịch hẹn này?"
      description={`${doctor.display_name}, ${formatTime(startsAt)} ${formatDateLong(startsAt)}. ${appointment.needs_action_reason ? "Hủy rồi thì không khôi phục được." : "Giờ khám sẽ mở lại cho người khác và không khôi phục được."}`}
      confirmLabel="Hủy lịch"
      cancelLabel="Giữ lịch"
      tone="danger"
      onConfirm={cancel}
    >
      <Field label="Lý do hủy" hint="Không bắt buộc">
        <Textarea rows={3} maxLength={MAX_REASON} value={reason} onChange={(event) => setReason(event.target.value)} placeholder="Ví dụ: bận việc đột xuất" />
      </Field>
    </ConfirmDialog>
  );
}
