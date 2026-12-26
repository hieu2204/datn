"use client";

import { ArrowRight } from "lucide-react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Button, type ButtonProps } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Textarea } from "@/components/ui/input";
import { toast } from "@/components/ui/toast";
import { isSlotsQuery } from "@/features/booking/queries";
import { SlotPicker } from "@/features/booking/slot-picker";
import { api } from "@/lib/api/client";
import { isApiError } from "@/lib/api/error";
import type { StaffAppointment } from "@/lib/api/types";
import { fieldErrors } from "@/lib/errors";
import { formatDateLong, formatTime, toDateStr } from "@/lib/format";
import { STAFF_KEY } from "./queries";
import { SlotError } from "./slot-error";

const MIN_REASON = 3;

/** Lễ tân đổi giờ hộ: cùng bác sĩ, không xét hạn 4 giờ và số lần đổi, nhưng phải có lý do. */
export function RescheduleVisit({ appointment, size = "sm", variant = "ghost" }: { appointment: StaffAppointment; size?: ButtonProps["size"]; variant?: ButtonProps["variant"] }) {
  const client = useQueryClient();
  const [open, setOpen] = useState(false);
  const [date, setDate] = useState<string | null>(null);
  const [startsAt, setStartsAt] = useState<string | null>(null);
  const [reason, setReason] = useState("");
  const { code, doctor, patient } = appointment;

  const mutation = useMutation({
    mutationFn: (starts_at: string) => api.post("/staff/appointments/{code}/reschedule", { params: { code }, body: { starts_at, reason: reason.trim() } }),
    onSuccess: (updated) => {
      toast.success(`Đã đổi lịch của ${patient.full_name}`, {
        description: `Giờ mới: ${formatTime(updated.starts_at)}, ${formatDateLong(updated.starts_at)}. Mã lịch giữ nguyên. Người có tài khoản sẽ nhận email và thông báo.`,
      });
      change(false);
    },
    onError: (error) => {
      if (isApiError(error, "SLOT_TAKEN", "SLOT_UNAVAILABLE", "PATIENT_BUSY")) setStartsAt(null);
    },
    onSettled: () => {
      void client.invalidateQueries({ queryKey: STAFF_KEY });
      void client.invalidateQueries({ predicate: isSlotsQuery });
    },
  });

  function change(next: boolean) {
    setOpen(next);
    if (next) return;
    setDate(null);
    setStartsAt(null);
    setReason("");
    mutation.reset();
  }

  function pick(next: string) {
    if (mutation.isError) mutation.reset();
    setDate(toDateStr(next));
    setStartsAt(next);
  }

  // Đang mở mà lịch vừa đổi trạng thái thì giữ hộp lại để người dùng đọc được câu lỗi.
  if (!appointment.allowed_actions.includes("reschedule") && !open) return null;
  const reasonError = fieldErrors(mutation.error).reason;

  return (
    <Dialog
      open={open}
      onOpenChange={change}
      dismissible={!mutation.isPending}
      size="lg"
      data-testid="reschedule-dialog"
      trigger={
        <Button variant={variant} size={size} data-testid="action-reschedule" aria-label={`Đổi giờ của ${patient.full_name}`} className="max-lg:h-11">
          Đổi giờ
        </Button>
      }
      title={`Đổi giờ khám của ${patient.full_name}`}
      description={`${code} · ${doctor.display_name}. Chỉ đổi giờ, giữ nguyên bác sĩ và mã lịch.`}
      footer={
        <>
          <Button variant="secondary" disabled={mutation.isPending} onClick={() => change(false)}>
            Giữ giờ cũ
          </Button>
          <Button
            data-testid="reschedule-submit"
            loading={mutation.isPending}
            disabled={startsAt === null || reason.trim().length < MIN_REASON}
            onClick={() => startsAt && mutation.mutate(startsAt)}
          >
            Xác nhận đổi giờ
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-5">
        <p className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-md bg-primary-50 px-4 py-3 text-sm tabular-nums" aria-live="polite">
          <span className="text-ink-muted">
            Giờ cũ: {formatTime(appointment.starts_at)}, {formatDateLong(appointment.starts_at)}
          </span>
          <ArrowRight aria-hidden className="size-4 text-ink-muted" />
          <span className="font-semibold text-primary-700">{startsAt ? `Giờ mới: ${formatTime(startsAt)}, ${formatDateLong(startsAt)}` : "Chọn giờ mới bên dưới"}</span>
        </p>
        {mutation.isError && !reasonError && <SlotError error={mutation.error} onPick={(slot) => pick(slot.starts_at)} />}
        <SlotPicker
          doctorIds={[doctor.id]}
          date={date}
          onDateChange={(next) => {
            setDate(next);
            setStartsAt(null);
          }}
          value={startsAt}
          pending={mutation.isPending ? startsAt : null}
          onSelect={(slot) => pick(slot.startsAt)}
        />
        <Field label="Lý do đổi giờ" required error={reasonError} hint="Ít nhất 3 ký tự. Chỉ lưu nội bộ, không gửi cho người bệnh.">
          <Textarea rows={2} maxLength={500} value={reason} placeholder="Ví dụ: bác sĩ nghỉ, đã gọi và người bệnh đồng ý" onChange={(event) => setReason(event.target.value)} />
        </Field>
      </div>
    </Dialog>
  );
}
