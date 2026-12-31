"use client";

import { Bot, Building2, Globe, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { DoctorAvatar } from "@/components/domain/doctor-card";
import { StatusBadge } from "@/components/domain/status-badge";
import type { Channel, DoctorBrief, StaffAppointment } from "@/lib/api/types";
import { useServerNow } from "@/lib/clock";
import { cn } from "@/lib/cn";
import { actionReasonLabels, channelLabels, genderLabels } from "@/lib/labels";

const channelIcons: Record<Channel, LucideIcon> = { web: Globe, ai_chat: Bot, counter: Building2 };

export function ChannelLabel({ channel, className }: { channel: Channel; className?: string }) {
  const Icon = channelIcons[channel];
  return (
    <span className={cn("inline-flex items-center gap-1.5 whitespace-nowrap", className)}>
      <Icon aria-hidden className="size-4 shrink-0" />
      {channelLabels[channel]}
    </span>
  );
}

type Person = Pick<StaffAppointment["patient"], "id" | "full_name" | "gender" | "age" | "phone_masked">;

export const personFacts = ({ gender, age }: Pick<Person, "gender" | "age">) => `${genderLabels[gender]} · ${age} tuổi`;

/** Tên và số điện thoại đã che; lễ tân bấm vào tên để mở hồ sơ. */
export function PatientCell({ patient, linked = false, detail = patient.phone_masked ?? "Chưa có số điện thoại" }: { patient: Person; linked?: boolean; detail?: string }) {
  return (
    <span className="block min-w-0">
      {linked ? (
        <Link href={`/le-tan/tra-cuu?bn=${encodeURIComponent(patient.id)}`} className="rounded-sm font-medium text-ink underline-offset-4 hover:text-primary-700 hover:underline">
          {patient.full_name}
        </Link>
      ) : (
        <span className="font-medium text-ink">{patient.full_name}</span>
      )}
      <span className="block text-13 text-ink-muted tabular-nums">{detail}</span>
    </span>
  );
}

export function DoctorCell({ doctor, className }: { doctor: DoctorBrief; className?: string }) {
  return (
    <span className={cn("flex min-w-0 items-center gap-3", className)}>
      <DoctorAvatar doctor={doctor} size="sm" />
      <span className="min-w-0">
        <span className="block truncate text-ink">{doctor.display_name}</span>
        <span className="block truncate text-13 text-ink-muted">
          {doctor.department.name} · {doctor.room}
        </span>
      </span>
    </span>
  );
}

/** Số phút từ mốc `iso` tới giờ máy chủ; âm khi chưa tới. */
export function useMinutesSince() {
  const now = useServerNow();
  return (iso: string | null) => (now === null || iso === null ? null : Math.floor((now - Date.parse(iso)) / 60_000));
}

/** Trạng thái, kèm lý do cần đổi giờ hoặc số phút trễ khi quá giờ hẹn mà chưa đến. */
export function LiveStatus({ appointment }: { appointment: StaffAppointment }) {
  const minutesSince = useMinutesSince();
  const late = appointment.status === "confirmed" ? (minutesSince(appointment.starts_at) ?? 0) : 0;
  const reason = appointment.needs_action_reason;
  return (
    <span className="flex flex-col items-start gap-1">
      <StatusBadge status={appointment.status} affected={Boolean(appointment.needs_action_reason)} />
      {reason && <span className="pl-1 text-xs font-medium text-warning">Cần đổi giờ: {actionReasonLabels[reason].toLocaleLowerCase("vi")}</span>}
      {appointment.no_show_excused && <span className="pl-1 text-xs font-medium text-ink-muted">Đã gỡ, không tính khóa</span>}
      {!reason && late > 0 && late < 24 * 60 && <span className="pl-1 text-xs font-medium whitespace-nowrap text-warning">Trễ {formatMinutes(late)}</span>}
    </span>
  );
}

export function formatMinutes(minutes: number): string {
  if (minutes < 1) return "chưa tới 1 phút";
  if (minutes < 60) return `${minutes} phút`;
  const rest = minutes % 60;
  return `${Math.floor(minutes / 60)} giờ${rest ? ` ${rest} phút` : ""}`;
}
