"use client";

import { useMutation } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, Check, Clock, Info, Stethoscope, UserRound, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, isApiError } from "@/lib/api/client";
import type { Hold, Me, SlotRef } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { formatDateLong, formatTime } from "@/lib/format";
import { BookingSummary } from "@/components/domain/appointment";
import { Stepper } from "@/components/domain/stepper";
import { PageHeader } from "@/components/layout/page-header";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/states";
import { toast, toastError } from "@/components/ui/toast";
import { BookingError, HoldAlarm, HoldBar, HoldExistsDialog, HoldExpiredDialog, ResumeHold } from "./hold-ui";
import { LoginDialog } from "./login-dialog";
import { StaffNotice } from "./patient-gate";
import { useCreateHold, useCurrentHold, useDepartmentDoctors, useDoctor, usePatients, useRefreshAfterBooking, useReleaseHold, useWantedSlot, vnIso } from "./queries";
import { dateOf, type PickedSlot } from "./slot-picker";
import { PrepareAside, StepDoctor } from "./step-doctor";
import { StepPatient } from "./step-patient";
import { PolicyAside, StepReview } from "./step-review";
import { StepSlot } from "./step-slot";
import { useMe } from "@/lib/session";

type Step = 1 | 2 | 3 | 4;

const steps = ["Chọn khoa, bác sĩ", "Chọn ngày giờ", "Người đi khám", "Xác nhận"];
const headings: Record<Step, { title: string; icon: LucideIcon }> = {
  1: { title: "Chọn chuyên khoa và bác sĩ", icon: Stethoscope },
  2: { title: "Chọn ngày và giờ khám", icon: Clock },
  3: { title: "Chọn người đi khám", icon: UserRound },
  4: { title: "Kiểm tra lịch hẹn", icon: Check },
};

/** Thông tin cá nhân chỉ nằm trong bộ nhớ của trang, không lên URL hay localStorage. */
interface Personal {
  patientId: string | null;
  reason: string;
  /** null: chưa đụng tới, mặc định theo hồ sơ có thẻ hay chưa. */
  useBhyt: boolean | null;
  remindEmail: boolean;
}
const emptyPersonal: Personal = { patientId: null, reason: "", useBhyt: null, remindEmail: true };

const isDate = (value: string | null): value is string => value !== null && /^\d{4}-\d{2}-\d{2}$/.test(value);
const isTime = (value: string | null): value is string => value !== null && /^\d{2}:\d{2}$/.test(value);
const isHold = (value: unknown): value is Hold => typeof value === "object" && value !== null && "hold_id" in value;

export function BookingFlow() {
  const router = useRouter();
  const params = useSearchParams();
  const { me, isError: meFailed, error: meError, refetch: refetchMe } = useMe();
  const holdQuery = useCurrentHold();
  const patients = usePatients();
  const createHold = useCreateHold();
  const releaseHold = useReleaseHold();
  const refresh = useRefreshAfterBooking();

  const [personal, setPersonal] = useState<Personal>(emptyPersonal);
  const [owner, setOwner] = useState<string | null>(null);
  const [slotError, setSlotError] = useState<unknown>(null);
  const [exists, setExists] = useState<{ hold: Hold; wanted: PickedSlot; next: boolean } | null>(null);
  const [expiredId, setExpiredId] = useState<string | null>(null);
  const [login, setLogin] = useState<{ resume: (() => void) | null } | null>(null);
  /** Giờ đang gửi đi giữ, để ô giờ nhấp nháy đúng chỗ. */
  const [pending, setPending] = useState<string | null>(null);

  // Người khác đăng nhập vào giữa chừng: bỏ lý do khám và người khám của tài khoản trước.
  if (me && me.id !== owner) {
    if (owner !== null) setPersonal(emptyPersonal);
    setOwner(me.id);
  }

  // --- Đọc trạng thái từ URL ---
  const doctorId = params.get("bac-si");
  const doctor = useDoctor(doctorId).data;
  const departmentId = params.get("khoa") ?? doctor?.department.id ?? null;
  const team = useDepartmentDoctors(doctorId ? null : departmentId).data;
  const date = params.get("ngay");
  const time = params.get("gio");
  const requested = Math.min(4, Math.max(1, Number(params.get("buoc")) || 1)) as Step;

  const current = holdQuery.data?.hold ?? null;
  // Giữ chỗ để đổi lịch thuộc về trang đổi lịch, không dùng cho luồng đặt mới.
  const bookingHold = current && !current.for_appointment_code ? current : null;
  const matches = bookingHold !== null && (doctorId ? bookingHold.doctor.id === doctorId : bookingHold.doctor.department.id === departmentId);
  const slotHold = matches ? bookingHold : null;

  const holdLoading = me === undefined || (me?.role === "patient" && holdQuery.isPending);
  const canPickTime = Boolean(doctorId || departmentId);
  // Bác sĩ giữ chỗ có thể khác bác sĩ trên URL (chế độ "bác sĩ nào cũng được").
  const acceptsBhyt = useDoctor(bookingHold?.doctor.id ?? null).data?.accepts_bhyt ?? true;
  const patient = patients.data?.items.find(({ id }) => id === personal.patientId) ?? patients.data?.items.find(({ relation }) => relation === "self") ?? patients.data?.items[0];

  const confirm = useMutation({
    mutationFn: (body: { hold: Hold; patientId: string; useBhyt: boolean }) =>
      api.post("/appointments", {
        body: {
          hold_id: body.hold.hold_id,
          patient_id: body.patientId,
          reason: personal.reason.trim() || null,
          use_bhyt: body.useBhyt,
          remind_email: personal.remindEmail,
          policy_accepted: true,
        },
      }),
    onSuccess: ({ code }) => {
      refresh();
      router.replace(`/dat-lich/thanh-cong/${code}`);
    },
    onError: (error, { hold }) => {
      if (isApiError(error, "HOLD_EXPIRED")) setExpiredId(hold.hold_id);
      if (isApiError(error, "NOT_FOUND")) void patients.refetch();
      if (isApiError(error, "UNAUTHENTICATED", "SESSION_EXPIRED")) setLogin({ resume: null });
    },
  });
  const submitting = confirm.isPending || confirm.isSuccess;

  let step: Step = requested;
  if (step >= 3 && !bookingHold && !holdLoading && !submitting) step = canPickTime ? 2 : 1;
  if (step === 2 && !canPickTime) step = 1;
  if (step === 4 && patients.data && !patient && !submitting) step = 3;
  const sentBack = requested >= 3 && step === 2;

  // Giờ có sẵn trên đường dẫn, ví dụ vừa đăng ký xong quay lại: chọn lại nếu còn trống, mất rồi thì nói rõ.
  const linked = step === 2 && !slotHold && isDate(date) && isTime(time) ? { date, time } : null;
  const wanted = useWantedSlot(doctorId ? [doctorId] : (team?.items.map(({ id }) => id) ?? []), linked?.date ?? null, linked?.time ?? null);

  // --- Điều hướng ---
  function navigate(patch: Record<string, string | null>, mode: "push" | "replace" = "replace") {
    const next = new URLSearchParams(window.location.search);
    for (const [key, value] of Object.entries(patch)) {
      if (value === null) next.delete(key);
      else next.set(key, value);
    }
    // Next đồng bộ useSearchParams theo pushState nên không phải gọi lại máy chủ, dữ liệu các bước còn nguyên.
    const url = `/dat-lich?${next.toString().replaceAll("%3A", ":")}`;
    if (mode === "push") window.history.pushState(null, "", url);
    else window.history.replaceState(null, "", url);
  }
  const goTo = (target: Step) => {
    confirm.reset();
    setSlotError(null);
    navigate({ buoc: String(target) }, "push");
  };

  const top = useRef<HTMLDivElement>(null);
  const shownStep = useRef(step);
  useEffect(() => {
    if (shownStep.current === step) return;
    shownStep.current = step;
    window.scrollTo({ top: 0 });
    top.current?.focus({ preventScroll: true });
  }, [step]);

  // --- Giữ chỗ ---
  async function requestHold(slot: PickedSlot, { replace = false, next = false }: { replace?: boolean; next?: boolean } = {}) {
    setSlotError(null);
    setPending(slot.startsAt);
    try {
      const hold = await createHold.mutateAsync({ doctor_id: slot.doctorId, starts_at: slot.startsAt, replace });
      setExists(null);
      setExpiredId(null);
      navigate({ ngay: dateOf(hold.starts_at), gio: formatTime(hold.starts_at) });
      if (next) goTo(3);
    } catch (error) {
      if (isApiError(error, "UNAUTHENTICATED", "SESSION_EXPIRED")) {
        setLogin({ resume: () => void requestHold(slot, { replace, next }) });
      } else if (isApiError(error, "HOLD_EXISTS") && isHold(error.details.hold)) {
        setExists({ hold: error.details.hold, wanted: slot, next });
      } else {
        setExists(null);
        setSlotError(error);
        // Giờ không lấy được nữa thì bỏ chọn, để nút chính không mời giữ lại đúng giờ đó.
        if (isApiError(error, "SLOT_TAKEN", "SLOT_UNAVAILABLE")) navigate({ gio: null });
      }
    } finally {
      setPending(null);
    }
  }

  function selectSlot(slot: PickedSlot, next = false) {
    navigate({ ngay: dateOf(slot.startsAt), gio: formatTime(slot.startsAt) });
    if (me === null) {
      setLogin({ resume: () => void requestHold(slot, { next }) });
      return;
    }
    // Đang nhìn thấy giờ mình giữ ở cùng màn hình mà bấm giờ khác nghĩa là muốn đổi, không cần hỏi lại.
    void requestHold(slot, { replace: slotHold !== null, next });
  }

  function continueFromSlot() {
    if (slotHold) goTo(3);
    else if (selected && wanted.doctorId) selectSlot({ doctorId: wanted.doctorId, startsAt: selected }, true);
  }

  const release = () => {
    if (!bookingHold) return;
    navigate({ gio: null });
    releaseHold.mutate(bookingHold.hold_id, { onSuccess: () => toast.success("Đã bỏ giữ chỗ"), onError: toastError });
  };

  const expire = useCallback((id: string) => setExpiredId(id), []);
  const currentId = bookingHold?.hold_id;
  const onExpire = useCallback(() => currentId && expire(currentId), [currentId, expire]);

  const preselected = linked && wanted.status === "open" ? vnIso(linked.date, linked.time) : null;
  const selected = pending ?? slotHold?.starts_at ?? preselected;
  const lostSlot = linked && wanted.status === "gone" && pending === null ? linked : null;

  if (me && me.role !== "patient") return <StaffNotice homePath={me.home_path} />;
  if (meFailed) return <ErrorState error={meError} onRetry={() => void refetchMe()} className="py-24" />;

  const { title, icon } = headings[step];
  const useBhyt = acceptsBhyt && (personal.useBhyt ?? Boolean(patient?.bhyt_masked));
  const update = (patch: Partial<Personal>) => setPersonal((old) => ({ ...old, ...patch }));
  const signedOut = me === null && owner !== null && step >= 3;
  const lockedUntil = me?.booking_locked_until ?? null;

  function submit() {
    if (!bookingHold || !patient) return;
    confirm.mutate({ hold: bookingHold, patientId: patient.id, useBhyt });
  }

  return (
    <>
      {step >= 3 && bookingHold && !submitting && <HoldBar hold={bookingHold} />}
      {bookingHold && !submitting && <HoldAlarm hold={bookingHold} onExpire={onExpire} />}

      <div className="border-b border-line bg-primary-50 lg:border-0 lg:bg-transparent">
        <div ref={top} tabIndex={-1} className="container-page py-4 outline-none lg:pt-10 lg:pb-6">
          <div className="flex items-center gap-1 lg:block">
            <Button
              variant="ghost"
              size="icon"
              aria-label={step === 1 ? "Về trang chủ" : "Quay lại bước trước"}
              disabled={submitting}
              onClick={() => (step === 1 ? router.push("/") : goTo((step - 1) as Step))}
              className="-ml-2.5 lg:hidden"
            >
              <ArrowLeft aria-hidden />
            </Button>
            <PageHeader
              title={title}
              icon={icon}
              size="lg"
              className="min-w-0 flex-1 [&_h1]:max-lg:text-xl [&_span[aria-hidden]]:max-lg:hidden"
              actions={
                <Link href="/tro-ly" className="group hidden items-center gap-2 rounded-sm font-semibold hover:text-primary-700 lg:inline-flex">
                  Cần hỗ trợ? Hỏi An Tâm AI
                  <ArrowRight aria-hidden className="size-4 transition-transform group-hover:translate-x-1" />
                </Link>
              }
            />
          </div>
          <Stepper steps={steps} current={step} onStepClick={submitting ? undefined : (target) => goTo(target as Step)} className="mt-3 lg:mt-5" />
        </div>
      </div>

      <div className="container-page pt-5 pb-40 lg:pt-0 lg:pb-16">
        {lockedUntil && step <= 2 && <BookingError error={new ApiError("ACCOUNT_LOCKED", "", 403, { locked_until: lockedUntil })} className="mb-6" />}

        {step === 1 && (
          <>
            {bookingHold && bookingHold.hold_id !== expiredId && <ResumeHold hold={bookingHold} releasing={releaseHold.isPending} onRelease={release} onResume={() => goTo(3)} />}
            <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_24rem]">
              <StepDoctor
                departmentId={departmentId}
                doctorId={doctorId}
                onDepartment={(id) => navigate({ khoa: id, "bac-si": null, ngay: null, gio: null })}
                onDoctor={(id) => navigate({ khoa: departmentId, "bac-si": id, ngay: null, gio: null })}
                onNext={() => goTo(2)}
              />
              <PrepareAside />
            </div>
          </>
        )}

        {step === 2 && (
          <StepSlot
            doctorId={doctorId}
            departmentId={departmentId}
            date={isDate(date) ? date : slotHold ? dateOf(slotHold.starts_at) : null}
            selected={selected}
            selectedDoctorId={wanted.doctorId}
            hold={slotHold}
            notice={
              lostSlot ? (
                <Alert tone="warning" title={`Giờ ${lostSlot.time}, ${formatDateLong(lostSlot.date)} không còn trống`} data-testid="slot-gone">
                  Giờ này đã có người chọn hoặc đã qua. Hãy chọn một giờ khác bên dưới.
                </Alert>
              ) : sentBack && (
                <Alert tone="info" icon={Info}>
                  Bạn chưa giữ giờ khám nào, hoặc giữ chỗ đã hết hạn. Hãy chọn một giờ để tiếp tục.
                </Alert>
              )
            }
            // Đang khóa thì đầu trang đã báo rồi.
            error={lockedUntil && isApiError(slotError, "ACCOUNT_LOCKED") ? null : slotError}
            pending={pending}
            releasing={releaseHold.isPending}
            onDate={(value) => navigate({ ngay: value, gio: null })}
            onSelect={(slot) => selectSlot(slot)}
            onSuggestion={(slot: SlotRef) => selectSlot({ doctorId: slot.doctor_id, startsAt: slot.starts_at })}
            onRelease={release}
            onBack={() => goTo(1)}
            onNext={continueFromSlot}
          />
        )}

        {step >= 3 &&
          (bookingHold ? (
            <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_24rem]">
              {step === 3 ? (
                <StepPatient
                  me={me}
                  hold={bookingHold}
                  patientId={patient?.id ?? null}
                  reason={personal.reason}
                  useBhyt={useBhyt}
                  onPatient={(id) => update({ patientId: id })}
                  onReason={(reason) => update({ reason })}
                  onUseBhyt={(value) => update({ useBhyt: value })}
                  onBack={() => goTo(2)}
                  onNext={() => goTo(4)}
                />
              ) : patient ? (
                <StepReview
                  hold={bookingHold}
                  patient={patient}
                  reason={personal.reason}
                  useBhyt={useBhyt}
                  remindEmail={personal.remindEmail}
                  error={isApiError(confirm.error, "HOLD_EXPIRED", "UNAUTHENTICATED", "SESSION_EXPIRED") ? null : confirm.error}
                  submitting={submitting}
                  onRemindEmail={(value) => update({ remindEmail: value })}
                  onEditTime={() => goTo(2)}
                  onEditPatient={() => goTo(3)}
                  onConfirm={submit}
                />
              ) : patients.isLoadingError ? (
                <ErrorState error={patients.error} onRetry={() => void patients.refetch()} retrying={patients.isFetching} />
              ) : (
                <Skeleton className="h-[30rem] rounded-lg" />
              )}
              <div className={cn(step === 3 && "max-lg:hidden")}>
                {step === 3 ? <BookingSummary title="Lịch hẹn của bạn" doctor={bookingHold.doctor} startsAt={bookingHold.starts_at} fee={bookingHold.fee} /> : <PolicyAside />}
              </div>
            </div>
          ) : (
            <LoadingRegion label="Đang tải giữ chỗ">
              <Skeleton className="h-[30rem] rounded-lg" />
            </LoadingRegion>
          ))}
      </div>

      <HoldExistsDialog
        hold={exists?.hold ?? null}
        wanted={exists && { startsAt: exists.wanted.startsAt, doctorName: nameOf(exists.wanted.doctorId, doctor, team?.items) }}
        pending={createHold.isPending}
        onReplace={() => exists && void requestHold(exists.wanted, { replace: true, next: exists.next })}
        onKeep={() => {
          if (!exists) return;
          const { hold } = exists;
          setExists(null);
          if (hold.for_appointment_code) return;
          void holdQuery.refetch();
          navigate({ khoa: hold.doctor.department.id, "bac-si": hold.doctor.id, ngay: dateOf(hold.starts_at), gio: formatTime(hold.starts_at) });
          goTo(3);
        }}
        onClose={() => setExists(null)}
      />
      <HoldExpiredDialog
        hold={bookingHold && expiredId === bookingHold.hold_id && step >= 2 && me ? bookingHold : null}
        pending={createHold.isPending}
        error={slotError}
        onRenew={() => bookingHold && void requestHold({ doctorId: bookingHold.doctor.id, startsAt: bookingHold.starts_at }).then(() => confirm.reset())}
        onPickAnother={() => {
          if (!bookingHold) return;
          navigate({ khoa: bookingHold.doctor.department.id, ngay: dateOf(bookingHold.starts_at), gio: null });
          // Giữ chỗ đã chết phía máy chủ; xóa để lưới giờ không còn đánh dấu giờ cũ.
          releaseHold.mutate(bookingHold.hold_id);
          goTo(2);
        }}
      />
      <LoginDialog
        open={login !== null || signedOut}
        expired={owner !== null}
        onOpenChange={(open) => {
          if (open) return;
          setLogin(null);
          if (signedOut) goTo(2);
        }}
        onSuccess={(account: Me) => {
          const resume = login?.resume;
          setLogin(null);
          if (account.role === "patient") resume?.();
        }}
      />
    </>
  );
}

function nameOf(id: string, doctor: { id: string; display_name: string } | undefined, team: readonly { id: string; display_name: string }[] | undefined): string {
  if (doctor?.id === id) return doctor.display_name;
  return team?.find((item) => item.id === id)?.display_name ?? "";
}
