"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Button, type ButtonProps } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Textarea } from "@/components/ui/input";
import { toast } from "@/components/ui/toast";
import { api } from "@/lib/api/client";
import type { StaffAppointment } from "@/lib/api/types";
import { fieldErrors } from "@/lib/errors";
import { formatDateLong, formatTime } from "@/lib/format";
import { STAFF_KEY } from "./queries";

/** Lễ tân hủy hộ khi bác sĩ nghỉ hoặc bệnh nhân gọi tới. Không xét hạn 4 giờ nhưng phải có lý do. */
export function CancelVisit({ appointment, size = "sm" }: { appointment: StaffAppointment; size?: ButtonProps["size"] }) {
  const client = useQueryClient();
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const { code, doctor, patient, starts_at: startsAt } = appointment;
  if (!appointment.allowed_actions.includes("cancel")) return null;

  async function cancel() {
    try {
      await api.post("/staff/appointments/{code}/cancel", { params: { code }, body: { reason: reason.trim() } });
    } catch (cause) {
      setError(fieldErrors(cause).reason ?? null);
      throw cause;
    } finally {
      void client.invalidateQueries({ queryKey: STAFF_KEY });
    }
    toast.success(`Đã hủy lịch của ${patient.full_name}`, { description: "Bệnh nhân có tài khoản sẽ nhận email và thông báo." });
  }

  return (
    <ConfirmDialog
      trigger={
        <Button variant="ghost" size={size} data-testid="action-cancel" aria-label={`Hủy lịch của ${patient.full_name}`} className="text-danger max-lg:h-11">
          Hủy lịch
        </Button>
      }
      title={`Hủy lịch của ${patient.full_name}?`}
      description={`${code} · ${doctor.display_name}, ${formatTime(startsAt)} ${formatDateLong(startsAt)}. Giờ khám sẽ mở lại cho người khác.`}
      confirmLabel="Hủy lịch"
      cancelLabel="Giữ lịch"
      tone="danger"
      confirmDisabled={reason.trim().length < 3}
      onConfirm={cancel}
    >
      <Field label="Lý do hủy" required error={error} hint="Bệnh nhân đọc được lý do này trên lịch hẹn.">
        <Textarea
          rows={3}
          maxLength={500}
          value={reason}
          placeholder="Ví dụ: bác sĩ nghỉ đột xuất"
          onChange={(event) => {
            setReason(event.target.value);
            setError(null);
          }}
        />
      </Field>
    </ConfirmDialog>
  );
}
