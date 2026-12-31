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

const kinds = {
  restore_arrival: {
    path: "/staff/appointments/{code}/arrived",
    action: "Đã đến",
    title: (name: string) => `${name} đã đến?`,
    effect: "Lịch chuyển lại thành Đã đến, vào hàng đợi và không còn tính là vắng mặt.",
    confirm: "Đưa lại hàng đợi",
    done: "Đã đưa lại vào hàng đợi:",
    testId: "action-restore-arrival",
  },
  excuse_no_show: {
    path: "/staff/appointments/{code}/excuse-no-show",
    action: "Gỡ vắng mặt",
    title: (name: string) => `Gỡ lần vắng của ${name}?`,
    effect: "Lịch vẫn ghi Vắng mặt nhưng không tính vào khóa đặt lịch. Tài khoản đang bị khóa vì lần này sẽ được mở lại.",
    confirm: "Gỡ lần vắng",
    done: "Đã gỡ lần vắng của",
    testId: "action-excuse-no-show",
  },
} as const;

type Kind = keyof typeof kinds;

/** Lễ tân sửa lịch bị đánh vắng nhầm. Hiện đúng những gì máy chủ cho phép. */
export function FixNoShow({ appointment, size = "sm" }: { appointment: StaffAppointment; size?: ButtonProps["size"] }) {
  return (["restore_arrival", "excuse_no_show"] as const)
    .filter((kind) => appointment.allowed_actions.includes(kind))
    .map((kind) => <FixButton key={kind} kind={kind} appointment={appointment} size={size} />);
}

function FixButton({ kind, appointment, size }: { kind: Kind; appointment: StaffAppointment; size: ButtonProps["size"] }) {
  const client = useQueryClient();
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const { code, doctor, patient, starts_at: startsAt } = appointment;
  const text = kinds[kind];

  async function send() {
    try {
      await api.post(text.path, { params: { code }, body: { reason: reason.trim() } });
    } catch (cause) {
      setError(fieldErrors(cause).reason ?? null);
      throw cause;
    } finally {
      void client.invalidateQueries({ queryKey: STAFF_KEY });
    }
    toast.success(`${text.done} ${patient.full_name}`);
  }

  return (
    <ConfirmDialog
      trigger={
        <Button variant="secondary" size={size} data-testid={text.testId} aria-label={`${text.action}: ${patient.full_name}`} className="max-lg:h-11">
          {text.action}
        </Button>
      }
      title={text.title(patient.full_name)}
      description={`${code} · ${doctor.display_name}, ${formatTime(startsAt)} ${formatDateLong(startsAt)}. ${text.effect}`}
      confirmLabel={text.confirm}
      confirmDisabled={reason.trim().length < 3}
      onConfirm={send}
    >
      <Field label="Lý do" required error={error} hint="Được ghi vào nhật ký thao tác.">
        <Textarea
          rows={3}
          maxLength={500}
          value={reason}
          onChange={(event) => {
            setReason(event.target.value);
            setError(null);
          }}
        />
      </Field>
    </ConfirmDialog>
  );
}
