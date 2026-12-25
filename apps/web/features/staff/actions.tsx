"use client";

import { CircleCheck, Play, UserCheck } from "lucide-react";
import { Button, type ButtonProps } from "@/components/ui/button";
import { toast, toastError } from "@/components/ui/toast";
import type { StaffAppointment } from "@/lib/api/types";
import { useStaffAction } from "./queries";

const quick = {
  check_in: { label: "Check-in", icon: UserCheck, testId: "action-check-in", variant: "primary" },
  start: { label: "Mời vào khám", icon: Play, testId: "action-start", variant: "soft" },
} as const;

interface QuickActionProps {
  appointment: StaffAppointment;
  size?: ButtonProps["size"];
  fullWidth?: boolean;
  onDone?: (appointment: StaffAppointment) => void;
}

/** Nút check-in hoặc mời vào khám. Hiện đúng những gì máy chủ cho phép trong `allowed_actions`. */
export function QuickActions({ appointment, size = "sm", fullWidth, onDone }: QuickActionProps) {
  const mutation = useStaffAction();
  const allowed = (["check_in", "start"] as const).filter((action) => appointment.allowed_actions.includes(action));
  if (allowed.length === 0) return null;
  return (
    <span className="flex flex-wrap gap-2">
      {allowed.map((action) => {
        const { label, icon: Icon, testId, variant } = quick[action];
        const mine = mutation.variables?.action === action;
        const pending = mutation.isPending && mine;
        return (
          <Button
            key={action}
            size={size}
            variant={variant}
            fullWidth={fullWidth}
            data-testid={testId}
            loading={pending}
            disabled={mutation.isPending || (mutation.isSuccess && mine)}
            aria-label={`${label} ${appointment.patient.full_name}`}
            className="max-lg:h-11"
            onClick={() =>
              mutation.mutate(
                { action, code: appointment.code },
                {
                  onSuccess: (updated) => {
                    announce(action, updated);
                    onDone?.(updated);
                  },
                  onError: toastError,
                },
              )
            }
          >
            {!pending && <Icon aria-hidden />}
            {label}
          </Button>
        );
      })}
    </span>
  );
}

export function announce(action: "check_in" | "start" | "complete", { patient, doctor }: StaffAppointment) {
  const text = {
    check_in: { title: `Đã check-in ${patient.full_name}`, description: `Mời tới ${doctor.room}, ${doctor.display_name}` },
    start: { title: `${patient.full_name} đang khám`, description: `${doctor.display_name} · ${doctor.room}` },
    complete: { title: `Đã hoàn thành ca khám của ${patient.full_name}`, description: "Ghi chú đã được lưu." },
  }[action];
  toast.success(text.title, { description: text.description, icon: <CircleCheck className="size-5 text-success" /> });
}
