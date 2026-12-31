"use client";

import { Calendar, Check, Info, Star } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import { formatTime } from "@/lib/format";
import type { Appointment } from "@/lib/api/types";
import { AppointmentDetails, AppointmentQr, AppointmentTimeline } from "@/components/domain/appointment";
import { ReviewItem } from "@/components/domain/review-item";
import { ReviewStatusBadge, StatusBadge } from "@/components/domain/status-badge";
import { PageHeader } from "@/components/layout/page-header";
import { Alert } from "@/components/ui/alert";
import { Breadcrumb } from "@/components/ui/breadcrumb";
import { Button } from "@/components/ui/button";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/states";
import { AffectedNotice } from "./affected-notice";
import { AppointmentActions, appointmentPath, hasActions, useBlockedText } from "./appointment-actions";
import { useAppointment } from "./queries";
import { ReceiptPanel } from "./receipt-panel";
import { ReminderPanel, ResultPanel } from "./visit-extras";
import { VisitQueue } from "./visit-queue";

const ARRIVE_EARLY_MS = 15 * 60_000;

function Panel({ title, action, children }: { title: string; action?: ReactNode; children: ReactNode }) {
  return (
    <section className="rounded-lg border border-line bg-surface p-5 shadow-xs lg:p-6">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}

const stateNotes: Partial<Record<Appointment["status"], { tone: "info" | "success" | "neutral" | "warning"; text: string }>> = {
  in_progress: { tone: "info", text: "Bạn đang trong ca khám." },
  completed: { tone: "success", text: "Buổi khám đã hoàn thành. Cảm ơn bạn đã đến An Tâm." },
  cancelled: { tone: "neutral", text: "Lịch hẹn đã hủy, không cần đến bệnh viện." },
  no_show: { tone: "warning", text: "Lịch được ghi nhận vắng mặt vì quá giờ hẹn. Vắng mặt nhiều lần có thể bị tạm khóa đặt lịch." },
};

export function AppointmentDetailView({ code }: { code: string }) {
  const { data: appointment, error, isPending, isLoadingError, isFetching, refetch } = useAppointment(code);
  const blockedText = useBlockedText();
  if (isPending) {
    return (
      <LoadingRegion label="Đang tải lịch hẹn" className="flex flex-col gap-5">
        <Skeleton className="h-14 w-80 max-w-full" />
        <div className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,1fr)_20rem]">
          <Skeleton className="h-112 rounded-lg" />
          <Skeleton className="h-80 rounded-lg" />
        </div>
      </LoadingRegion>
    );
  }
  if (isLoadingError || !appointment) {
    return (
      <ErrorState
        error={error}
        retrying={isFetching}
        onRetry={() => void refetch()}
        className="rounded-lg border border-line bg-surface py-20"
        action={
          <Button asChild variant="secondary">
            <Link href="/tai-khoan/lich-hen">Về Lịch của tôi</Link>
          </Button>
        }
      />
    );
  }

  const note = stateNotes[appointment.status];
  // Lịch cần xử lý đã có khối riêng ở đầu trang; đừng mời mang giấy tờ và mã QR tới một giờ không ai khám.
  const affected = appointment.needs_action_reason !== null;
  const expected = appointment.status === "confirmed" && !affected;
  const blocked = affected ? null : blockedText(appointment);
  // Lịch đã xong hoặc đã hủy không còn gì ở cột phải: để nội dung chiếm cả chiều ngang.
  const hasAside = appointment.can_review || expected;
  const checklist = [
    appointment.use_bhyt ? "Thẻ BHYT (căn cước gắn chip, VNeID hoặc VssID)" : "Căn cước công dân",
    "Kết quả xét nghiệm, phim chụp cũ (nếu có)",
    "Danh sách thuốc đang dùng",
  ];
  return (
    <div>
      <Breadcrumb items={[{ label: "Tài khoản", href: "/tai-khoan" }, { label: "Lịch của tôi", href: "/tai-khoan/lich-hen" }, { label: "Chi tiết" }]} />
      <div className="mt-4">
        <StatusBadge status={appointment.status} affected={Boolean(appointment.needs_action_reason)} />
        <PageHeader title={`Lịch hẹn ${appointment.code}`} icon={Calendar} className="mt-2" />
      </div>
      {note && (
        <Alert tone={note.tone} className="mt-4">
          {note.text}
        </Alert>
      )}
      <AffectedNotice appointment={appointment} className="mt-4" />
      {appointment.status === "checked_in" && <VisitQueue code={appointment.code} />}
      <div className={cn("mt-5 grid grid-cols-1 items-start gap-5", hasAside && "xl:grid-cols-[minmax(0,1fr)_20rem]")}>
        <div className="flex min-w-0 flex-col gap-5 max-xl:order-last">
          <div>
            <AppointmentDetails appointment={appointment} actions={hasActions(appointment, true) ? <AppointmentActions appointment={appointment} detailed /> : undefined} />
            {blocked && (
              <p className="mt-2.5 flex items-start gap-2 px-1 text-13 text-ink-muted">
                <Info aria-hidden className="mt-0.5 size-4 shrink-0" />
                {blocked}
              </p>
            )}
          </div>
          {appointment.status === "completed" && <ResultPanel appointment={appointment} />}
          {appointment.status === "completed" && <ReceiptPanel code={appointment.code} />}
          {appointment.review && (
            <Panel title="Đánh giá của bạn" action={<ReviewStatusBadge status={appointment.review.status} />}>
              <ReviewItem review={appointment.review} />
            </Panel>
          )}
          <Panel title="Tiến trình lịch hẹn">
            <AppointmentTimeline items={appointment.timeline} />
          </Panel>
        </div>
        <div className={cn("flex flex-col gap-5", !hasAside && "hidden")}>
          {expected && appointment.qr_token && (
            <section className="relative overflow-hidden rounded-lg border border-line bg-surface p-5 shadow-md before:absolute before:inset-x-0 before:top-0 before:h-1 before:bg-primary-600 lg:p-6">
              <h2 className="mb-4 text-lg font-semibold">Mã check-in</h2>
              <AppointmentQr qrToken={appointment.qr_token} code={appointment.code} />
              <p className="mt-3 text-center text-13 text-ink-muted">
                Đưa mã này cho quầy tiếp đón khi đến bệnh viện. Nên đến lúc {formatTime(Date.parse(appointment.starts_at) - ARRIVE_EARLY_MS)}, sớm hơn giờ hẹn 15 phút.
              </p>
            </section>
          )}
          {appointment.can_review && (
            <section className="rounded-lg bg-accent-50 p-5 lg:p-6">
              <h2 className="flex items-center gap-2 font-semibold text-accent-700">
                <Star aria-hidden className="size-5 fill-current" />
                Buổi khám thế nào?
              </h2>
              <p className="mt-1.5 text-sm">Đánh giá của bạn giúp người bệnh khác chọn bác sĩ.</p>
              <Button asChild variant="accent" className="mt-4">
                <Link href={`${appointmentPath(appointment.code)}/danh-gia`}>Viết đánh giá</Link>
              </Button>
            </section>
          )}
          {expected && <ReminderPanel appointment={appointment} />}
          {expected && (
            <Panel title="Cần mang theo">
              <ul className="flex flex-col gap-3 text-sm">
                {checklist.map((item) => (
                  <li key={item} className="flex items-start gap-3">
                    <Check aria-hidden className="mt-0.5 size-4.5 shrink-0 text-success" strokeWidth={2.5} />
                    {item}
                  </li>
                ))}
              </ul>
            </Panel>
          )}
        </div>
      </div>
    </div>
  );
}
