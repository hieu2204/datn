"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarPlus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/choice";
import { ErrorState } from "@/components/ui/states";
import { toastError } from "@/components/ui/toast";
import { api } from "@/lib/api/client";
import type { Appointment } from "@/lib/api/types";
import { formatDateTime } from "@/lib/format";
import { useBlockedText } from "./appointment-actions";
import { appointmentKey } from "./queries";

/** Kết quả khám và đơn thuốc; bác sĩ chưa ghi thì không hiện gì. */
export function ResultPanel({ appointment }: { appointment: Appointment }) {
  const code = appointment.code;
  const { data, error, isLoadingError, refetch } = useQuery({
    queryKey: ["visit-result", code],
    queryFn: ({ signal }) => api.get("/appointments/{code}/result", { params: { code }, signal }),
  });
  if (isLoadingError) return <ErrorState error={error} onRetry={() => void refetch()} />;
  const result = data?.result;
  if (!result) return null;
  return (
    <section className="rounded-lg border border-line bg-surface p-5 shadow-xs lg:p-6" data-testid="visit-result">
      <h2 className="text-lg font-semibold">Kết quả khám · {appointment.patient.full_name}</h2>
      <p className="mb-3 text-13 text-ink-muted">
        Lịch {code} · {formatDateTime(appointment.starts_at)} · {appointment.doctor.display_name}
      </p>
      {result.diagnosis && (
        <>
          <h3 className="text-13 text-ink-muted">Chẩn đoán</h3>
          <p className="mb-3 text-sm whitespace-pre-line wrap-break-word">{result.diagnosis}</p>
        </>
      )}
      {result.prescription.length > 0 && (
        <>
          <h3 className="text-13 text-ink-muted">Đơn thuốc</h3>
          <ol className="mb-3 list-decimal pl-5 text-sm">
            {result.prescription.map((item, index) => (
              <li key={index} className="py-1 wrap-break-word">
                <span className="font-medium">
                  {item.name} {item.dose}
                </span>{" "}
                · {item.quantity}
                {item.instruction && <span className="block text-ink-muted">{item.instruction}</span>}
              </li>
            ))}
          </ol>
        </>
      )}
      {result.advice && (
        <>
          <h3 className="text-13 text-ink-muted">Lời dặn</h3>
          <p className="text-sm whitespace-pre-line wrap-break-word">{result.advice}</p>
        </>
      )}
    </section>
  );
}

const icsTime = (iso: string) => new Date(iso).toISOString().replace(/[-:]|\.\d{3}/g, "");
const icsText = (value: string) => value.replace(/([\\;,])/g, "\\$1");

/** Tệp .ics để thêm vào lịch điện thoại; tạo ngay trên máy, không gửi đi đâu. */
function downloadIcs(appointment: Appointment) {
  const lines = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//An Tam//Lich kham//VI",
    "BEGIN:VEVENT",
    `UID:${appointment.code}@antam`,
    `DTSTAMP:${icsTime(appointment.created_at)}`,
    `DTSTART:${icsTime(appointment.starts_at)}`,
    `DTEND:${icsTime(appointment.ends_at)}`,
    `SUMMARY:${icsText(`Khám ${appointment.doctor.department.name} · Bệnh viện An Tâm`)}`,
    `LOCATION:${icsText(appointment.doctor.room)}`,
    `DESCRIPTION:${icsText(`${appointment.doctor.display_name}. Mã lịch ${appointment.code}.`)}`,
    "BEGIN:VALARM",
    "TRIGGER:-PT2H",
    "ACTION:DISPLAY",
    "DESCRIPTION:Sắp đến giờ khám",
    "END:VALARM",
    "END:VEVENT",
    "END:VCALENDAR",
  ];
  const url = URL.createObjectURL(new Blob([lines.join("\r\n")], { type: "text/calendar;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `${appointment.code}.ics`;
  link.click();
  URL.revokeObjectURL(url);
}

export function ReminderPanel({ appointment }: { appointment: Appointment }) {
  const client = useQueryClient();
  const toggle = useMutation({
    mutationFn: (enabled: boolean) => api.put("/appointments/{code}/notify-earlier", { params: { code: appointment.code }, body: { enabled } }),
    onSuccess: () => client.invalidateQueries({ queryKey: appointmentKey(appointment.code) }),
    onError: toastError,
  });
  const blockedText = useBlockedText();
  // Không còn đổi được lịch thì báo giờ sớm vô ích: khóa nút bật, vẫn cho tắt.
  const blocked = appointment.can_reschedule ? null : blockedText(appointment);
  return (
    <section className="rounded-lg border border-line bg-surface p-5 shadow-xs lg:p-6">
      <Button variant="secondary" fullWidth onClick={() => downloadIcs(appointment)}>
        <CalendarPlus aria-hidden />
        Thêm vào lịch điện thoại
      </Button>
      <Switch
        className="mt-3"
        label="Báo khi có giờ sớm hơn"
        description={appointment.can_reschedule ? "Chỉ báo, không tự đổi lịch của bạn." : ["Không bật được vì lịch này không còn đổi giờ được.", blocked].filter(Boolean).join(" ")}
        checked={appointment.notify_earlier}
        disabled={toggle.isPending || (!appointment.can_reschedule && !appointment.notify_earlier)}
        onCheckedChange={(enabled) => toggle.mutate(enabled)}
      />
    </section>
  );
}
