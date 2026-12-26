"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowDown, ArrowLeft, CalendarClock, Phone } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useState } from "react";
import { api, ApiError, isApiError } from "@/lib/api/client";
import type { Appointment, Hold, SlotRef } from "@/lib/api/types";
import { errorMessage } from "@/lib/errors";
import { AffectedNotice } from "@/features/account/affected-notice";
import { formatDateLong, formatTime } from "@/lib/format";
import { HOTLINE, telHref } from "@/lib/site";
import { patientLabel } from "@/components/domain/appointment";
import { DoctorBanner } from "@/components/domain/doctor-card";
import { HoldCountdown } from "@/components/domain/hold-countdown";
import { PageHeader } from "@/components/layout/page-header";
import { Alert } from "@/components/ui/alert";
import { Breadcrumb } from "@/components/ui/breadcrumb";
import { Button } from "@/components/ui/button";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/states";
import { toast } from "@/components/ui/toast";
import { appointmentKey, useAppointment } from "./booking-success";
import { BookingError, HoldAlarm, HoldExistsDialog, HoldExpiredDialog } from "./hold-ui";
import { ActionBar, StepCard } from "./layout";
import { PatientGate } from "./patient-gate";
import { useCreateHold, useCurrentHold, useHospital, useIsDesktop, useRefreshAfterBooking, useReleaseHold } from "./queries";
import { dateOf, SlotPicker, type PickedSlot } from "./slot-picker";

const isHold = (value: unknown): value is Hold => typeof value === "object" && value !== null && "hold_id" in value;

function MomentBox({ label, startsAt, tone }: { label: string; startsAt: string | null; tone: "old" | "new" }) {
  return (
    <div className={tone === "old" ? "rounded-md bg-subtle p-4" : "rounded-md border border-primary-200 bg-primary-50 p-4"}>
      <p className="text-13 text-ink-muted">{label}</p>
      {startsAt ? (
        <>
          <p className={tone === "old" ? "text-lg font-semibold text-ink-muted line-through" : "text-xl font-bold text-primary-700"}>{formatTime(startsAt)}</p>
          <p className="text-sm">{formatDateLong(startsAt)}</p>
        </>
      ) : (
        <p className="mt-1 text-sm font-medium">Chọn một giờ bên cạnh</p>
      )}
    </div>
  );
}

function RescheduleForm({ appointment }: { appointment: Appointment }) {
  const router = useRouter();
  const client = useQueryClient();
  const isDesktop = useIsDesktop();
  const hospital = useHospital();
  const holdQuery = useCurrentHold();
  const createHold = useCreateHold();
  const releaseHold = useReleaseHold();
  const refresh = useRefreshAfterBooking();
  const [date, setDate] = useState<string | null>(null);
  const [pending, setPending] = useState<string | null>(null);
  const [slotError, setSlotError] = useState<unknown>(null);
  const [exists, setExists] = useState<{ hold: Hold; wanted: PickedSlot } | null>(null);
  const [expiredId, setExpiredId] = useState<string | null>(null);

  const { code, doctor } = appointment;
  const current = holdQuery.data?.hold ?? null;
  const hold = current?.for_appointment_code === code ? current : null;

  const move = useMutation({
    mutationFn: (holdId: string) => api.post("/appointments/{code}/reschedule", { params: { code }, body: { hold_id: holdId } }),
    onSuccess: (updated) => {
      toast.success("Đã đổi lịch", { description: `${formatTime(updated.starts_at)}, ${formatDateLong(updated.starts_at)}. Mã lịch ${code} giữ nguyên.` });
      refresh();
      router.replace(`/tai-khoan/lich-hen/${code}`);
    },
    onError: (error, holdId) => {
      if (isApiError(error, "HOLD_EXPIRED")) setExpiredId(holdId);
      // Lịch đã đổi trạng thái ở nơi khác: tải lại để hiện đúng lý do bị chặn.
      if (isApiError(error, "TOO_LATE", "MAX_RESCHEDULES", "INVALID_STATE")) void client.invalidateQueries({ queryKey: appointmentKey(code) });
    },
  });
  const submitting = move.isPending || move.isSuccess;

  async function requestHold(slot: PickedSlot, replace: boolean) {
    setSlotError(null);
    move.reset();
    setPending(slot.startsAt);
    setDate(dateOf(slot.startsAt));
    try {
      await createHold.mutateAsync({ doctor_id: slot.doctorId, starts_at: slot.startsAt, replace, for_appointment_code: code });
      setExists(null);
      setExpiredId(null);
    } catch (error) {
      if (isApiError(error, "HOLD_EXISTS") && isHold(error.details.hold)) setExists({ hold: error.details.hold, wanted: slot });
      else {
        setExists(null);
        setSlotError(error);
      }
    } finally {
      setPending(null);
    }
  }

  const holdId = hold?.hold_id;
  const onExpire = useCallback(() => holdId && setExpiredId(holdId), [holdId]);
  const moveError = isApiError(move.error, "HOLD_EXPIRED") ? null : move.error;
  const error = moveError ?? (isApiError(slotError, "UNAUTHENTICATED", "SESSION_EXPIRED") ? null : slotError);
  const remaining = appointment.max_reschedules - appointment.reschedule_count;
  const affected = appointment.needs_action_reason !== null;
  const submit = () => hold && move.mutate(hold.hold_id);

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_24rem]">
      {hold && !submitting && <HoldAlarm hold={hold} onExpire={onExpire} />}
      <StepCard className="flex flex-col gap-6">
        <DoctorBanner doctor={doctor} />
        {affected ? (
          <AffectedNotice appointment={appointment} choosing />
        ) : (
          <Alert tone="info">Bạn còn đổi được {remaining} lần. Lịch cũ vẫn giữ nguyên tới khi bạn bấm Xác nhận đổi lịch.</Alert>
        )}
        {Boolean(error) && <BookingError error={error} onPickSlot={(slot: SlotRef) => void requestHold({ doctorId: slot.doctor_id, startsAt: slot.starts_at }, hold !== null)} />}
        <SlotPicker
          doctorIds={[doctor.id]}
          date={date ?? (hold ? dateOf(hold.starts_at) : null)}
          onDateChange={setDate}
          value={pending ?? hold?.starts_at ?? null}
          pending={pending ?? (submitting ? "" : null)}
          onSelect={(slot) => void requestHold(slot, hold !== null)}
        />
      </StepCard>
      <aside className="flex flex-col gap-5 rounded-lg border border-line bg-surface p-5 shadow-sm lg:sticky lg:top-24 lg:p-6">
        <div>
          <h2 className="text-xl font-semibold">Đổi giờ khám</h2>
          <p className="mt-1 text-sm text-ink-muted">
            {code} · {patientLabel(appointment.patient)}
          </p>
        </div>
        <div className="flex flex-col gap-2">
          <MomentBox label="Giờ cũ" startsAt={appointment.starts_at} tone="old" />
          <ArrowDown aria-hidden className="mx-auto size-5 text-ink-muted" />
          <MomentBox label="Giờ mới" startsAt={hold?.starts_at ?? null} tone="new" />
        </div>
        {isDesktop && (
          <>
            {hold && <HoldCountdown expiresAt={hold.expires_at} />}
            <Button size="lg" fullWidth disabled={!hold} loading={submitting || pending !== null} onClick={submit} data-testid="confirm-reschedule">
              Xác nhận đổi lịch
            </Button>
            <Button variant="ghost" asChild>
              <Link href={`/tai-khoan/lich-hen/${code}`}>{affected ? "Quay lại lịch hẹn" : "Giữ nguyên lịch cũ"}</Link>
            </Button>
          </>
        )}
        {hospital && !affected && (
          <p className="text-13 text-ink-muted">
            Đổi hoặc hủy được trước giờ khám ít nhất {hospital.policies.change_cancel_min_hours} tiếng, tối đa {hospital.policies.max_reschedules} lần.
          </p>
        )}
      </aside>
      {!isDesktop && (
        <ActionBar className="flex-col items-stretch gap-2">
          {hold && <HoldCountdown expiresAt={hold.expires_at} prefix={formatTime(hold.starts_at)} className="py-2" />}
          <Button size="lg" disabled={!hold} loading={submitting || pending !== null} onClick={submit} data-testid="confirm-reschedule">
            {hold ? "Xác nhận đổi lịch" : "Chọn giờ mới để đổi"}
          </Button>
        </ActionBar>
      )}
      <HoldExistsDialog
        hold={exists?.hold ?? null}
        wanted={exists && { startsAt: exists.wanted.startsAt, doctorName: doctor.display_name }}
        pending={createHold.isPending}
        onReplace={() => exists && void requestHold(exists.wanted, true)}
        onKeep={() => {
          const other = exists?.hold;
          setExists(null);
          if (other && !other.for_appointment_code) router.push("/dat-lich?buoc=3");
        }}
        onClose={() => setExists(null)}
      />
      <HoldExpiredDialog
        hold={hold && expiredId === hold.hold_id ? hold : null}
        pending={createHold.isPending}
        error={slotError}
        onRenew={() => hold && void requestHold({ doctorId: hold.doctor.id, startsAt: hold.starts_at }, false)}
        onPickAnother={() => {
          if (!hold) return;
          setSlotError(null);
          setDate(dateOf(hold.starts_at));
          releaseHold.mutate(hold.hold_id);
        }}
      />
    </div>
  );
}

function RescheduleContent({ code }: { code: string }) {
  const { data: appointment, isPending, error, refetch, isFetching } = useAppointment(code);
  const detailPath = `/tai-khoan/lich-hen/${code}`;
  if (isPending) {
    return (
      <LoadingRegion label="Đang tải lịch hẹn" className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_24rem]">
        <Skeleton className="h-[34rem] rounded-lg" />
        <Skeleton className="h-80 rounded-lg" />
      </LoadingRegion>
    );
  }
  if (!appointment) return <ErrorState error={error} onRetry={() => void refetch()} retrying={isFetching} />;
  if (!appointment.can_reschedule) {
    if (appointment.needs_action_reason) return <AffectedNotice appointment={appointment} named />;
    // `blocked_reason` là mã lỗi như khi gọi đổi lịch thật, nên dùng chung bảng câu chữ.
    const reason = new ApiError(appointment.blocked_reason ?? "INVALID_STATE", "", 409);
    return (
      <Alert
        tone="warning"
        title="Lịch này không đổi được nữa"
        data-testid="reschedule-blocked"
        action={
          <>
            <Button size="sm" variant="secondary" asChild>
              <Link href={detailPath}>Xem lịch hẹn</Link>
            </Button>
            <Button size="sm" variant="secondary" asChild>
              <a href={telHref(HOTLINE)}>
                <Phone aria-hidden />
                Gọi {HOTLINE}
              </a>
            </Button>
          </>
        }
      >
        {errorMessage(reason)}
      </Alert>
    );
  }
  return <RescheduleForm appointment={appointment} />;
}

export function Reschedule({ code }: { code: string }) {
  const detailPath = `/tai-khoan/lich-hen/${code}`;
  return (
    <PatientGate title="Đăng nhập để đổi lịch">
      <div className="container-page pt-6 pb-40 lg:pt-8 lg:pb-16">
        <Breadcrumb items={[{ label: "Lịch của tôi", href: "/tai-khoan/lich-hen" }, { label: code, href: detailPath }, { label: "Đổi lịch" }]} />
        <div className="mt-4 mb-6 flex items-center gap-2">
          <Button variant="ghost" size="icon" asChild className="-ml-2.5 lg:hidden">
            <Link href={detailPath} aria-label="Quay lại lịch hẹn">
              <ArrowLeft aria-hidden />
            </Link>
          </Button>
          <PageHeader title="Đổi lịch khám" icon={CalendarClock} size="lg" />
        </div>
        <RescheduleContent code={code} />
      </div>
    </PatientGate>
  );
}
