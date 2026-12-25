"use client";

import { CircleCheck, Star } from "lucide-react";
import Link from "next/link";
import { useState, type FormEvent } from "react";
import { api, isApiError } from "@/lib/api/client";
import type { Appointment, Criteria } from "@/lib/api/types";
import { errorMessage } from "@/lib/errors";
import { formatDateLong } from "@/lib/format";
import { DoctorAvatar, doctorPath } from "@/components/domain/doctor-card";
import { RatingInput } from "@/components/domain/rating";
import { criteriaKeys, criteriaLabels } from "@/components/domain/review-item";
import { PageHeader } from "@/components/layout/page-header";
import { Alert } from "@/components/ui/alert";
import { Breadcrumb } from "@/components/ui/breadcrumb";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Textarea } from "@/components/ui/input";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { appointmentPath } from "./appointment-actions";
import { useAppointment, useRefreshAppointments } from "./queries";

const MAX_COMMENT = 500;
const MISSING_SCORES = "Hãy chấm sao tổng thể và đủ bốn tiêu chí trước khi gửi.";
const noScores: Criteria = { chuyen_mon: 0, thai_do: 0, giai_thich: 0, thoi_gian_cho: 0 };

function ReviewForm({ appointment, onSent }: { appointment: Appointment; onSent: () => void }) {
  const refresh = useRefreshAppointments();
  const [rating, setRating] = useState(0);
  const [criteria, setCriteria] = useState(noScores);
  const [comment, setComment] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const complete = rating > 0 && criteriaKeys.every((key) => criteria[key] > 0);
  // Lời nhắc chấm thiếu tự mất khi đã chấm đủ, không đợi bấm gửi lần nữa.
  const shownError = error === MISSING_SCORES && complete ? null : error;

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!complete) {
      setError(MISSING_SCORES);
      return;
    }
    setSending(true);
    setError(null);
    try {
      await api.post("/appointments/{code}/review", { params: { code: appointment.code }, body: { rating, criteria, comment: comment.trim() } });
      onSent();
      void refresh();
    } catch (cause) {
      setError(errorMessage(cause));
      setSending(false);
      if (isApiError(cause, "REVIEW_NOT_ALLOWED")) void refresh();
    }
  }

  return (
    <form onSubmit={submit} className="rounded-lg border border-line bg-surface p-5 shadow-sm lg:p-8">
      <div className="flex items-center gap-4 border-b border-line pb-6">
        <DoctorAvatar doctor={appointment.doctor} />
        <div className="min-w-0">
          <p className="text-lg font-semibold">{appointment.doctor.display_name}</p>
          <p className="text-sm text-ink-muted">Khoa {appointment.doctor.department.name}</p>
          <p className="text-sm text-ink-muted">Khám {formatDateLong(appointment.starts_at)}</p>
        </div>
      </div>
      <div className="py-6">
        <p aria-hidden className="mb-2 font-semibold">
          Bạn hài lòng tới mức nào?
        </p>
        <RatingInput label="Điểm tổng thể" size="lg" value={rating} onChange={setRating} />
      </div>
      <div className="flex flex-col gap-2 rounded-16 bg-subtle p-4 lg:p-5">
        {criteriaKeys.map((key) => (
          <RatingInput key={key} label={criteriaLabels[key]} value={criteria[key]} onChange={(value) => setCriteria((current) => ({ ...current, [key]: value }))} />
        ))}
      </div>
      <Field label="Nhận xét" className="mt-6" hint={`${comment.length}/${MAX_COMMENT} ký tự. Không bắt buộc; đừng ghi thông tin sức khỏe riêng tư.`}>
        <Textarea value={comment} maxLength={MAX_COMMENT} rows={5} placeholder="Bác sĩ giải thích thế nào, thời gian chờ ra sao…" onChange={(event) => setComment(event.target.value)} />
      </Field>
      {shownError && (
        <Alert tone="danger" className="mt-5">
          {shownError}
        </Alert>
      )}
      <div className="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:items-center sm:justify-between">
        <p className="text-13 text-ink-muted">Đánh giá được kiểm duyệt trước khi hiện công khai, không kèm họ tên đầy đủ.</p>
        <Button type="submit" size="lg" loading={sending} data-testid="review-submit">
          Gửi đánh giá
        </Button>
      </div>
    </form>
  );
}

export function ReviewPageView({ code }: { code: string }) {
  const { data: appointment, error, isPending, isFetching, refetch } = useAppointment(code);
  const [sent, setSent] = useState(false);
  return (
    <div>
      <Breadcrumb items={[{ label: "Lịch của tôi", href: "/tai-khoan/lich-hen" }, { label: code, href: appointmentPath(code) }, { label: "Đánh giá" }]} />
      <PageHeader title="Đánh giá buổi khám" icon={Star} className="mt-4 mb-5" />
      {isPending && (
        <LoadingRegion>
          <Skeleton className="h-120 rounded-lg" />
        </LoadingRegion>
      )}
      {error && !appointment && <ErrorState error={error} retrying={isFetching} onRetry={() => void refetch()} className="rounded-lg border border-line bg-surface" />}
      {appointment &&
        (sent || appointment.review ? (
          <EmptyState
            icon={CircleCheck}
            className="rounded-lg border border-line bg-surface py-16 shadow-sm"
            title={sent ? "Cảm ơn bạn đã đánh giá" : "Bạn đã đánh giá buổi khám này"}
            description={
              !sent && appointment.review?.status === "approved"
                ? "Đánh giá đã được duyệt và đang hiện ở hồ sơ bác sĩ."
                : "Đánh giá đang chờ kiểm duyệt. Khi được duyệt, đánh giá sẽ hiện ở hồ sơ bác sĩ."
            }
            action={
              <>
                <Button asChild>
                  <Link href={appointmentPath(code)}>Xem lịch hẹn</Link>
                </Button>
                <Button asChild variant="secondary">
                  <Link href={doctorPath(appointment.doctor.id)}>Hồ sơ bác sĩ</Link>
                </Button>
              </>
            }
          />
        ) : appointment.can_review ? (
          <ReviewForm appointment={appointment} onSent={() => setSent(true)} />
        ) : (
          <EmptyState
            icon={Star}
            className="rounded-lg border border-line bg-surface py-16 shadow-sm"
            title="Chưa đánh giá được lịch này"
            description={appointment.status === "completed" ? "Đã quá thời hạn đánh giá." : "Bạn đánh giá được sau khi đã khám xong."}
            action={
              <Button asChild variant="secondary">
                <Link href={appointmentPath(code)}>Về chi tiết lịch hẹn</Link>
              </Button>
            }
          />
        ))}
    </div>
  );
}
