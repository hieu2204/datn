"use client";

import { Phone, PhoneCall } from "lucide-react";
import { useMutation } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import type { StaffAppointment } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { errorMessage } from "@/lib/errors";
import { telHref } from "@/lib/site";

type Person = Pick<StaffAppointment["patient"], "id" | "full_name" | "phone_masked">;

/** Số đầy đủ chỉ tải khi lễ tân bấm, vì mỗi lần xem là một dòng nhật ký. */
export function RevealPhone({ patient, className }: { patient: Person; className?: string }) {
  const mutation = useMutation({
    mutationFn: () => api.post("/staff/patients/{patient_id}/phone", { params: { patient_id: patient.id } }),
    // Rời trang là bỏ số khỏi bộ nhớ.
    gcTime: 0,
  });
  if (!patient.phone_masked) return <span className={cn("text-sm text-ink-muted", className)}>Chưa có số điện thoại</span>;
  const phone = mutation.data?.phone;
  return (
    <span className={cn("flex flex-col items-start gap-1", className)}>
      {phone ? (
        <>
          <a href={telHref(phone)} data-testid="patient-phone" aria-label={`Gọi ${patient.full_name}, số ${phone}`} className="touch-target inline-flex items-center gap-1.5 rounded-sm font-semibold text-primary-700 tabular-nums underline-offset-4 hover:underline">
            <PhoneCall aria-hidden className="size-4 shrink-0" />
            {phone}
          </a>
          <span role="status" className="text-xs text-ink-muted">
            Lần xem này đã ghi nhật ký
          </span>
        </>
      ) : (
        <>
          <span className="text-sm text-ink-muted tabular-nums">{patient.phone_masked}</span>
          <Button size="sm" variant="secondary" data-testid="reveal-phone" loading={mutation.isPending} aria-label={`Hiện số để gọi ${patient.full_name}`} className="max-lg:h-11" onClick={() => mutation.mutate()}>
            {!mutation.isPending && <Phone aria-hidden />}
            Hiện số để gọi
          </Button>
          {mutation.isError && (
            <span role="alert" className="text-xs text-danger">
              {errorMessage(mutation.error)}
            </span>
          )}
          {mutation.isSuccess && (
            <span role="status" className="text-xs text-ink-muted">
              Người bệnh không còn số điện thoại
            </span>
          )}
        </>
      )}
    </span>
  );
}
