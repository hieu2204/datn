"use client";

import { Calendar, CalendarCheck2, CalendarRange, CalendarX2, Clock, FileText, Phone, Play, Save, Shield } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useRef, useState } from "react";
import { StatusBadge } from "@/components/domain/status-badge";
import { PageHeader } from "@/components/layout/page-header";
import { Alert } from "@/components/ui/alert";
import { Avatar } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Textarea } from "@/components/ui/input";
import { LoadingRegion, Skeleton, SkeletonText } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { DataTable, type Column } from "@/components/ui/table";
import { toast } from "@/components/ui/toast";
import { api } from "@/lib/api/client";
import type { AppointmentStatus, StaffAppointment } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { errorMessage } from "@/lib/errors";
import { formatDateLong, formatTime } from "@/lib/format";
import { useMe } from "@/lib/session";
import { announce } from "./actions";
import { ChannelLabel, formatMinutes, LiveStatus, personFacts, useMinutesSince } from "./cells";
import { useDayAppointments, useHospital, useStaffAction } from "./queries";

const NOTE_LIMIT = 2000;
const pills: [AppointmentStatus, string][] = [
  ["completed", "đã khám"],
  ["in_progress", "đang khám"],
  ["checked_in", "đã đến"],
  ["confirmed", "chưa đến"],
  ["no_show", "vắng mặt"],
];

/** Ca nên mở sẵn: đang khám, rồi người đang đợi, rồi lịch kế tiếp. */
function defaultCase(items: readonly StaffAppointment[]) {
  return (["in_progress", "checked_in", "confirmed"] as const).map((status) => items.find((item) => item.status === status)).find(Boolean) ?? items[0];
}

export function DoctorToday() {
  const { me } = useMe();
  const doctorId = me?.doctor_id ?? null;
  const profile = useQuery({
    queryKey: ["doctor", doctorId],
    queryFn: ({ signal }) => api.get("/doctors/{doctor_id}", { params: { doctor_id: doctorId ?? "" }, signal }),
    enabled: doctorId !== null,
    staleTime: 10 * 60_000,
  });
  const day = useDayAppointments({ page_size: 100 });
  const [selectedCode, setSelectedCode] = useState<string | null>(null);
  // Ghi chú gõ dở giữ theo từng ca để chuyển qua lại không mất chữ.
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const panel = useRef<HTMLDivElement>(null);

  const items = day.data?.items ?? [];
  const selected = items.find((item) => item.code === selectedCode) ?? defaultCase(items);
  const stats = day.data?.stats;
  const place = profile.data ?? items[0]?.doctor;

  function select(code: string) {
    setSelectedCode(code);
    // Dưới 1280px khung chi tiết nằm trên danh sách nên cần đưa vào tầm nhìn.
    if (window.matchMedia("(max-width: 1279px)").matches) panel.current?.scrollIntoView({ block: "start", behavior: "smooth" });
  }

  const columns: Column<StaffAppointment>[] = [
    { key: "time", header: "Giờ", strong: true, nowrap: true, cell: (row) => <span className="tabular-nums">{formatTime(row.starts_at)}</span> },
    {
      key: "patient",
      header: "Bệnh nhân",
      cell: (row) => (
        <button type="button" aria-pressed={row.code === selected?.code} onClick={() => select(row.code)} className="touch-target rounded-sm text-left">
          <span className="block font-medium text-ink underline-offset-4 hover:text-primary-700 hover:underline">{row.patient.full_name}</span>
          <span className="block text-13 text-ink-muted">{personFacts(row.patient)}</span>
        </button>
      ),
    },
    { key: "reason", header: "Lý do khám", className: "max-w-60", cell: (row) => <span className="line-clamp-2">{row.reason ?? "Không ghi"}</span> },
    { key: "channel", header: "Kênh đặt", cell: (row) => <ChannelLabel channel={row.channel} /> },
    { key: "status", header: "Trạng thái", cell: (row) => <LiveStatus appointment={row} /> },
  ];

  return (
    <>
      <PageHeader
        title="Lịch khám hôm nay"
        icon={Calendar}
        tone="teal"
        description={[day.data && formatDateLong(day.data.date), place && `Khoa ${place.department.name}`, place?.room].filter(Boolean).join(" · ") || "Đang tải lịch khám"}
        actions={
          <Button variant="secondary" asChild>
            <Link href="/bs/tuan">
              <CalendarRange aria-hidden />
              Lịch tuần
            </Link>
          </Button>
        }
      />
      {day.isLoadingError ? (
        <ErrorState error={day.error} onRetry={() => void day.refetch()} retrying={day.isFetching} className="mt-6 rounded-16 border border-line bg-surface" />
      ) : (
        <div className="mt-6 grid grid-cols-1 items-start gap-5 xl:grid-cols-[minmax(0,1fr)_20.5rem]">
          <div className="min-w-0">
            {stats ? (
              <ul className="mb-4 flex flex-wrap gap-2 text-sm font-medium" aria-label="Số lịch theo trạng thái">
                <li className="rounded-full bg-primary-900 px-4 py-1.5 text-on-dark">{stats.total} lịch hẹn</li>
                {pills
                  .filter(([status]) => stats[status] > 0)
                  .map(([status, label]) => (
                    <li key={status} className="rounded-full border border-line bg-surface px-4 py-1.5 shadow-xs">
                      {stats[status]} {label}
                    </li>
                  ))}
              </ul>
            ) : (
              <Skeleton className="mb-4 h-8 w-80 max-w-full rounded-full" />
            )}
            <DataTable
              columns={columns}
              rows={items}
              rowKey={(row) => row.code}
              caption="Lịch khám hôm nay"
              loading={day.isPending}
              skeletonRows={7}
              rowClassName={(row) => cn("[&>td:first-child]:border-l-3", row.code === selected?.code ? "bg-primary-50/70 [&>td:first-child]:border-l-primary-600" : "[&>td:first-child]:border-l-transparent")}
              empty={<EmptyState icon={CalendarX2} title="Hôm nay bạn không có lịch khám" description="Lịch đặt mới trong ngày sẽ tự hiện ở đây." />}
              renderCard={(row) => (
                <button
                  type="button"
                  aria-pressed={row.code === selected?.code}
                  onClick={() => select(row.code)}
                  className={cn("w-full rounded-16 border bg-surface p-4 text-left shadow-xs", row.code === selected?.code ? "border-primary-600" : "border-line")}
                >
                  <span className="flex items-start justify-between gap-3">
                    <span className="flex gap-3">
                      <span className="font-semibold tabular-nums">{formatTime(row.starts_at)}</span>
                      <span>
                        <span className="block font-medium">{row.patient.full_name}</span>
                        <span className="block text-13 text-ink-muted">{personFacts(row.patient)}</span>
                      </span>
                    </span>
                    <LiveStatus appointment={row} />
                  </span>
                  <span className="mt-2.5 line-clamp-2 text-sm text-ink-muted">{row.reason ?? "Không ghi lý do khám"}</span>
                </button>
              )}
            />
          </div>
          <div ref={panel} className="scroll-mt-18 max-xl:order-first xl:sticky xl:top-8">
            {day.isPending ? (
              <LoadingRegion label="Đang tải ca khám">
                <Card radius="lg">
                  <Skeleton className="h-7 w-40" />
                  <SkeletonText lines={6} className="mt-5" />
                </Card>
              </LoadingRegion>
            ) : (
              selected && (
                <CasePanel
                  key={selected.code}
                  appointment={selected}
                  draft={drafts[selected.code] ?? selected.doctor_note ?? ""}
                  onDraft={(text) => setDrafts((current) => ({ ...current, [selected.code]: text }))}
                />
              )
            )}
          </div>
        </div>
      )}
    </>
  );
}

const panelTitles: Record<AppointmentStatus, string> = {
  confirmed: "Lịch kế tiếp",
  checked_in: "Đang đợi khám",
  in_progress: "Đang khám",
  completed: "Đã khám",
  cancelled: "Lịch đã hủy",
  no_show: "Vắng mặt",
};

/** Chi tiết một ca: chỉ hiện nút mà máy chủ cho phép. */
export function CasePanel({ appointment, draft, onDraft }: { appointment: StaffAppointment; draft: string; onDraft: (text: string) => void }) {
  const { patient, allowed_actions: allowed } = appointment;
  const mutation = useStaffAction();
  const hospital = useHospital();
  const minutesSince = useMinutesSince();
  const running = appointment.status === "in_progress" ? minutesSince(appointment.started_at) : null;
  const canWrite = allowed.includes("note") || allowed.includes("complete");
  const dirty = draft !== (appointment.doctor_note ?? "");
  const facts = [
    {
      icon: Clock,
      label: "Giờ hẹn",
      value: [formatTime(appointment.starts_at), appointment.checked_in_at && `check-in lúc ${formatTime(appointment.checked_in_at)}`].filter(Boolean).join(" · "),
    },
    { icon: Shield, label: "BHYT", value: appointment.use_bhyt ? (patient.bhyt_masked ?? "Có dùng, chưa có số thẻ") : "Không dùng" },
    { icon: Phone, label: "Điện thoại", value: patient.phone_masked ?? "Chưa có" },
    { icon: FileText, label: "Lý do khám", value: appointment.reason ?? "Bệnh nhân không ghi" },
  ];

  return (
    <Card radius="lg" aria-label="Chi tiết ca khám" role="region" className={cn("animate-fade-in", appointment.status === "in_progress" && "border-warning shadow-md")}>
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-lg font-semibold">{panelTitles[appointment.status]}</h2>
        <StatusBadge status={appointment.status} />
      </div>
      {running !== null && (
        <p className="mt-1 flex items-center gap-2 text-13 text-ink-muted">
          <span aria-hidden className="size-2 animate-pulse rounded-full bg-warning" />
          Đã khám {formatMinutes(Math.max(0, running))}
        </p>
      )}
      <div className="mt-4 flex items-center gap-3.5">
        <Avatar name={patient.full_name} size="md" tone="primary" />
        <div className="min-w-0">
          <p className="font-semibold">{patient.full_name}</p>
          <p className="text-13 text-ink-muted">{personFacts(patient)}</p>
          <p className="text-13 text-ink-muted tabular-nums">{appointment.code}</p>
        </div>
      </div>
      <dl className="mt-5 flex flex-col gap-3.5 text-sm">
        {facts.map(({ icon: Icon, label, value }) => (
          <div key={label}>
            <dt className="flex items-center gap-1.5 text-13 text-ink-muted">
              <Icon aria-hidden className="size-4" />
              {label}
            </dt>
            <dd className="mt-0.5 wrap-break-word">{value}</dd>
          </div>
        ))}
      </dl>

      {canWrite ? (
        <Field label="Ghi chú sau khám" className="mt-4" hint={`${draft.length}/${NOTE_LIMIT} ký tự${dirty ? " · chưa lưu" : ""}`}>
          <Textarea data-testid="doctor-note" rows={5} maxLength={NOTE_LIMIT} value={draft} placeholder="Chẩn đoán, chỉ định, dặn dò" onChange={(event) => onDraft(event.target.value)} />
        </Field>
      ) : (
        appointment.doctor_note && (
          <div className="mt-4 rounded-md bg-subtle p-4 text-sm">
            <p className="text-13 text-ink-muted">Ghi chú sau khám</p>
            <p className="mt-1 whitespace-pre-line wrap-break-word">{appointment.doctor_note}</p>
          </div>
        )
      )}

      {mutation.isError && (
        <Alert tone="danger" className="mt-4">
          {errorMessage(mutation.error)}
        </Alert>
      )}
      {allowed.length > 0 && (
        <div className="mt-5 flex flex-col gap-2.5">
          {allowed.includes("start") && (
            <Button
              fullWidth
              size="lg"
              data-testid="action-start"
              loading={mutation.isPending}
              onClick={() => mutation.mutate({ action: "start", code: appointment.code }, { onSuccess: (updated) => announce("start", updated) })}
            >
              {!mutation.isPending && <Play aria-hidden />}
              Bắt đầu khám
            </Button>
          )}
          {allowed.includes("complete") && (
            <ConfirmDialog
              trigger={
                <Button fullWidth size="lg" data-testid="action-complete" disabled={mutation.isPending}>
                  <CalendarCheck2 aria-hidden />
                  Hoàn thành khám
                </Button>
              }
              title="Hoàn thành ca khám?"
              description={`${patient.full_name} · ${formatTime(appointment.starts_at)}. Sau bước này không sửa được ghi chú.`}
              confirmLabel="Hoàn thành"
              onConfirm={async () => {
                announce("complete", await mutation.mutateAsync({ action: "complete", code: appointment.code, note: draft.trim() }));
              }}
            >
              {draft.trim() ? <p className="rounded-md bg-subtle p-4 text-sm whitespace-pre-line">{draft.trim()}</p> : <Alert tone="warning">Ca này chưa có ghi chú sau khám.</Alert>}
            </ConfirmDialog>
          )}
          {allowed.includes("note") && (
            <Button
              fullWidth
              variant="secondary"
              disabled={!dirty}
              loading={mutation.isPending && mutation.variables.action === "note"}
              onClick={() => mutation.mutate({ action: "note", code: appointment.code, note: draft }, { onSuccess: () => toast.success("Đã lưu ghi chú") })}
            >
              <Save aria-hidden />
              Lưu ghi chú
            </Button>
          )}
        </div>
      )}
      {appointment.status === "confirmed" && hospital.data && (
        <p className="mt-4 text-13 text-ink-muted">Lịch quá {hospital.data.policies.no_show_after_minutes} phút chưa check-in sẽ tự chuyển sang Vắng mặt.</p>
      )}
    </Card>
  );
}
