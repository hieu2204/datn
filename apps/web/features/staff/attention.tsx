"use client";

import { CalendarCheck, ListTodo, UserRoundX } from "lucide-react";
import Link from "next/link";
import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { DataTable, type Column } from "@/components/ui/table";
import type { ActionReason, StaffAppointment } from "@/lib/api/types";
import { useServerNow } from "@/lib/clock";
import { formatDateLong, formatTime } from "@/lib/format";
import { actionReasonLabels } from "@/lib/labels";
import { CancelVisit } from "./cancel-visit";
import { DoctorCell, PatientCell, personFacts } from "./cells";
import { ATTENTION_LIVE_MS, useAttention } from "./queries";
import { RescheduleVisit } from "./reschedule-visit";
import { RevealPhone } from "./reveal-phone";

/** Lịch bệnh viện không còn phục vụ đúng giờ đã hẹn (gọi người bệnh rồi đổi hoặc hủy) và lịch đã đến bỏ quên từ ngày trước. */
export function Attention() {
  const query = useAttention({ intervalMs: ATTENTION_LIVE_MS });
  const total = query.data?.items.length;
  const columns: Column<StaffAppointment>[] = [
    { key: "time", header: "Giờ đã hẹn", strong: true, nowrap: true, cell: (row) => <OldTime appointment={row} /> },
    { key: "patient", header: "Người bệnh", cell: (row) => <PatientCell patient={row.patient} linked detail={`${personFacts(row.patient)} · ${row.code}`} /> },
    { key: "reason", header: "Lý do", cell: (row) => <Reason reason={row.needs_action_reason} /> },
    { key: "doctor", header: "Bác sĩ · Khoa", className: "max-xl:hidden", cell: (row) => <DoctorCell doctor={row.doctor} /> },
    { key: "phone", header: "Điện thoại", nowrap: true, cell: (row) => <RevealPhone patient={row.patient} /> },
    { key: "actions", header: "Thao tác", cell: (row) => <Actions appointment={row} /> },
  ];

  return (
    <>
      <PageHeader
        title="Cần xử lý"
        icon={ListTodo}
        tone="teal"
        description={total ? `${total} lịch hẹn cần xử lý. Hãy gọi từng người để đổi giờ, hủy hoặc đóng lịch.` : "Lịch bị ảnh hưởng khi đổi lịch làm việc, và lịch đã đến nhưng chưa đóng từ ngày trước"}
      />
      <div className="mt-6">
        {query.isLoadingError ? (
          <ErrorState error={query.error} onRetry={() => void query.refetch()} retrying={query.isFetching} className="rounded-16 border border-line bg-surface" />
        ) : (
          <DataTable
            data-testid="attention-list"
            caption="Lịch hẹn cần xử lý"
            columns={columns}
            rows={query.data?.items ?? []}
            rowKey={(row) => row.code}
            loading={query.isPending}
            empty={<EmptyState icon={CalendarCheck} title="Không có lịch nào cần xử lý" description="Khi bác sĩ nghỉ đột xuất hoặc bệnh viện nghỉ lễ, những người đã đặt lịch sẽ hiện ở đây để bạn gọi và đổi giờ cho họ." />}
            renderCard={(row) => (
              <article className="rounded-16 border border-line bg-surface p-4 shadow-xs">
                <div className="flex items-start justify-between gap-3">
                  <OldTime appointment={row} />
                  <Reason reason={row.needs_action_reason} />
                </div>
                <div className="mt-3 grid gap-3 border-t border-line pt-3 text-sm">
                  <PatientCell patient={row.patient} linked detail={`${personFacts(row.patient)} · ${row.code}`} />
                  <DoctorCell doctor={row.doctor} />
                  <RevealPhone patient={row.patient} />
                </div>
                <div className="mt-3 border-t border-line pt-3">
                  <Actions appointment={row} />
                </div>
              </article>
            )}
          />
        )}
      </div>
    </>
  );
}

function OldTime({ appointment: { starts_at: startsAt } }: { appointment: StaffAppointment }) {
  const now = useServerNow();
  return (
    <span className="block font-medium text-ink tabular-nums">
      {formatTime(startsAt)}
      <span className="block text-13 font-normal text-ink-muted">{formatDateLong(startsAt)}</span>
      {now !== null && Date.parse(startsAt) < now && <span className="block text-13 font-medium text-danger">Đã qua giờ hẹn</span>}
    </span>
  );
}

function Reason({ reason }: { reason: ActionReason | null }) {
  // Không có lý do đổi lịch làm việc thì là người đã đến từ ngày trước mà lịch chưa đóng.
  return <Badge tone="warning">{reason ? actionReasonLabels[reason] : "Đã đến, chưa đóng lịch"}</Badge>;
}

function Actions({ appointment }: { appointment: StaffAppointment }) {
  const canMove = appointment.allowed_actions.includes("reschedule");
  return (
    <span className="flex flex-col items-start gap-2">
      <span className="flex flex-wrap items-center gap-2">
        <RescheduleVisit appointment={appointment} variant="primary" />
        <CancelVisit appointment={appointment} />
      </span>
      {!canMove && appointment.status === "confirmed" && (
        <span className="flex max-w-60 items-start gap-1.5 text-13 whitespace-normal text-ink-muted">
          <UserRoundX aria-hidden className="mt-0.5 size-4 shrink-0" />
          <span>
            Bác sĩ này không nhận khám nữa. Hủy lịch, rồi{" "}
            <Link href={`/le-tan/dat-ho?bn=${encodeURIComponent(appointment.patient.id)}`} className="touch-target font-medium text-primary-700 underline underline-offset-4">
              đặt hộ bác sĩ khác
            </Link>
            .
          </span>
        </span>
      )}
    </span>
  );
}
