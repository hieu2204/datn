"use client";

import { useMutation } from "@tanstack/react-query";
import { ArrowRight, Check, Clock, FileText, MapPin, Shield, Stethoscope, Wallet } from "lucide-react";
import Link from "next/link";
import { useCallback, useState } from "react";
import { api, isApiError } from "@/lib/api/client";
import type { Appointment, ChatCard } from "@/lib/api/types";
import { formatDateLong, formatMoney, formatTime } from "@/lib/format";
import { relationLabels } from "@/lib/labels";
import { useMe } from "@/lib/session";
import { HoldCountdown } from "@/components/domain/hold-countdown";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/choice";
import { Field } from "@/components/ui/field";
import { InfoList } from "@/components/ui/info-list";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { toast, toastError } from "@/components/ui/toast";
import { BookingError, HoldAlarm } from "@/features/booking/hold-ui";
import { LoginDialog } from "@/features/booking/login-dialog";
import { PatientDialog } from "@/features/booking/patient-form";
import { useCurrentHold, useDoctor, usePatients, useRefreshAfterBooking, useReleaseHold } from "@/features/booking/queries";

type BookingCardData = Extract<ChatCard, { type: "booking" }>;

function Booked({ appointment }: { appointment: Appointment }) {
  return (
    <section role="group" aria-label="Đã đặt lịch" className="animate-pop-in rounded-lg border border-line bg-surface p-5 shadow-md">
      <div className="flex items-center gap-3">
        <span aria-hidden className="flex size-11 shrink-0 items-center justify-center rounded-full bg-success-bg text-success">
          <Check className="size-6" strokeWidth={2.5} />
        </span>
        <div role="status">
          <p className="text-lg font-semibold">Đặt lịch thành công</p>
          <p className="text-sm text-ink-muted">
            Mã lịch hẹn{" "}
            <span data-testid="appointment-code" className="font-semibold text-primary-700">
              {appointment.code}
            </span>
          </p>
        </div>
      </div>
      <InfoList
        className="my-4 border-y border-line py-4"
        items={[
          { icon: Stethoscope, label: "Bác sĩ", value: `${appointment.doctor.display_name} · ${appointment.doctor.department.name}` },
          { icon: Clock, label: "Thời gian", value: `${formatTime(appointment.starts_at)} · ${formatDateLong(appointment.starts_at)}` },
          { icon: MapPin, label: "Địa điểm", value: appointment.doctor.room },
          { icon: Shield, label: "Người khám", value: appointment.patient.full_name },
        ]}
      />
      <Button asChild>
        <Link href={`/tai-khoan/lich-hen/${appointment.code}`}>
          Xem phiếu hẹn và mã QR
          <ArrowRight aria-hidden />
        </Link>
      </Button>
    </section>
  );
}

interface BookingCardProps {
  card: BookingCardData;
  conversationId: string | null;
  /** Hội thoại đã khóa vì dấu hiệu khẩn cấp. */
  locked: boolean;
  /** Còn câu hỏi an toàn chưa trả lời: máy chủ từ chối xác nhận. */
  triageOpen: boolean;
  busy: boolean;
  onChangeTime: () => void;
}

export function BookingCard({ card, conversationId, locked, triageOpen, busy, onChangeTime }: BookingCardProps) {
  const { me } = useMe();
  const { doctor, starts_at: startsAt, hold_id: holdId, fee } = card.hold;
  const current = useCurrentHold();
  const patients = usePatients();
  const detail = useDoctor(doctor.id);
  const releaseHold = useReleaseHold();
  const refresh = useRefreshAfterBooking();
  const [pickedId, setPickedId] = useState<string | null>(card.patient_id);
  const [pickedBhyt, setPickedBhyt] = useState<boolean | null>(null);
  const [remindEmail, setRemindEmail] = useState(true);
  const [adding, setAdding] = useState(false);
  const [login, setLogin] = useState(false);
  const [expiredId, setExpiredId] = useState<string | null>(null);

  const items = patients.data?.items ?? [];
  const patient = items.find(({ id }) => id === pickedId) ?? items.find(({ relation }) => relation === "self") ?? items[0];
  const acceptsBhyt = detail.data?.accepts_bhyt ?? true;
  const useBhyt = acceptsBhyt && (pickedBhyt ?? Boolean(patient?.bhyt_masked));

  const confirm = useMutation({
    mutationFn: (patientId: string) =>
      api.post("/appointments", {
        body: {
          hold_id: holdId,
          patient_id: patientId,
          reason: card.reason,
          use_bhyt: useBhyt,
          remind_email: remindEmail,
          policy_accepted: true,
          conversation_id: conversationId,
        },
      }),
    onSuccess: refresh,
    onError: (error) => {
      if (isApiError(error, "HOLD_EXPIRED")) setExpiredId(holdId);
      if (isApiError(error, "UNAUTHENTICATED", "SESSION_EXPIRED")) setLogin(true);
    },
  });
  const onExpire = useCallback(() => setExpiredId(holdId), [holdId]);

  if (confirm.data) return <Booked appointment={confirm.data} />;
  // Có dấu hiệu khẩn cấp: máy chủ đã nhả giờ, không còn gì để xác nhận.
  if (locked) return null;

  const active = current.data?.hold?.hold_id === holdId ? current.data.hold : null;
  const usable = active !== null && expiredId !== holdId;
  const moment = `${formatTime(startsAt)} · ${formatDateLong(startsAt)}`;

  if (!usable && !current.isPending) {
    return (
      <section role="group" data-testid="ai-booking-card" data-state="inactive" aria-label="Thẻ đặt lịch đã hết hiệu lực" className="rounded-lg border border-line bg-surface p-4 text-sm shadow-xs sm:p-5">
        <p className="font-semibold">
          {doctor.display_name}, {moment}
        </p>
        <p className="mt-1 text-ink-muted">Giờ này không còn được giữ cho bạn nữa.</p>
        <Button size="sm" variant="secondary" disabled={busy} onClick={onChangeTime} className="mt-3">
          Xem giờ còn trống
        </Button>
      </section>
    );
  }

  const error = isApiError(confirm.error, "HOLD_EXPIRED", "UNAUTHENTICATED", "SESSION_EXPIRED") ? null : confirm.error;
  return (
    <section role="group" data-testid="ai-booking-card" data-state="active" aria-label="Xác nhận lịch hẹn" className="animate-pop-in rounded-lg border border-primary-200 bg-surface p-4 shadow-md sm:p-5">
      {active && <HoldAlarm hold={active} onExpire={onExpire} />}
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">Xác nhận lịch hẹn</h2>
        <HoldCountdown expiresAt={card.hold.expires_at} appearance="badge" />
      </div>
      <InfoList
        items={[
          { icon: Stethoscope, label: "Bác sĩ", value: `${doctor.display_name} · ${doctor.department.name}` },
          { icon: Clock, label: "Thời gian", value: moment },
          { icon: MapPin, label: "Địa điểm", value: doctor.room },
          { icon: FileText, label: "Lý do khám", value: card.reason },
          { icon: Wallet, label: "Phí khám", value: `${formatMoney(fee)}, thanh toán tại quầy` },
        ]}
      />
      <div className="mt-4 border-t border-line pt-4">
        {patients.isPending ? (
          <Skeleton className="h-11 rounded-md" />
        ) : patients.isLoadingError ? (
          <Alert tone="danger" action={<Button size="sm" variant="secondary" onClick={() => void patients.refetch()}>Thử lại</Button>}>
            Chưa tải được hồ sơ người khám.
          </Alert>
        ) : patient ? (
          <Field
            label="Người khám"
            action={
              items.length < (patients.data?.limit ?? 0) && (
                <button type="button" onClick={() => setAdding(true)} className="touch-target rounded-sm text-13 font-medium text-primary-700 hover:underline">
                  Thêm người
                </button>
              )
            }
          >
            <Select
              value={patient.id}
              onValueChange={setPickedId}
              disabled={confirm.isPending}
              options={items.map(({ id, full_name: name, relation }) => ({ value: id, label: `${name} (${relationLabels[relation].toLocaleLowerCase("vi")})` }))}
            />
          </Field>
        ) : (
          <Alert tone="info" action={<Button size="sm" onClick={() => setAdding(true)}>Thêm người khám</Button>}>
            Bạn chưa có hồ sơ người khám. Thêm một hồ sơ để đặt lịch, giờ vẫn được giữ.
          </Alert>
        )}
        <div className="mt-2 flex flex-col lg:gap-1">
          <Checkbox
            label="Khám theo bảo hiểm y tế"
            description={acceptsBhyt ? undefined : `${doctor.display_name} không nhận khám BHYT.`}
            disabled={!acceptsBhyt || confirm.isPending}
            checked={useBhyt}
            onCheckedChange={setPickedBhyt}
          />
          <Checkbox label="Nhận email nhắc lịch trước 24 giờ và 2 giờ" disabled={confirm.isPending} checked={remindEmail} onCheckedChange={setRemindEmail} />
        </div>
      </div>
      {error && <BookingError error={error} onChangeTime={onChangeTime} className="mt-3" />}
      {triageOpen && (
        <Alert tone="warning" className="mt-3">
          Hãy trả lời câu hỏi an toàn bên dưới trước khi xác nhận lịch.
        </Alert>
      )}
      <p className="mt-3 text-13 text-ink-muted">
        Lịch hẹn chỉ được tạo khi bạn bấm Xác nhận. Bấm nút là bạn đồng ý với{" "}
        <Link href="/dieu-khoan" target="_blank" className="font-medium text-primary-700 underline-offset-4 hover:underline">
          chính sách đổi, hủy lịch
        </Link>
        .
      </p>
      <div className="mt-4 flex flex-col gap-2.5 sm:flex-row sm:flex-wrap">
        <Button size="lg" loading={confirm.isPending} disabled={!patient || busy || triageOpen || detail.isPending} onClick={() => patient && confirm.mutate(patient.id)} data-testid="confirm-booking" className="sm:h-11 sm:px-5 sm:text-sm">
          Xác nhận đặt lịch
        </Button>
        <div className="flex gap-2.5 max-sm:*:flex-1">
          <Button variant="secondary" disabled={busy || confirm.isPending} onClick={onChangeTime} className="lg:h-11">
            Chọn giờ khác
          </Button>
          <Button
            variant="ghost"
            loading={releaseHold.isPending}
            disabled={confirm.isPending}
            onClick={() => releaseHold.mutate(holdId, { onSuccess: () => toast.success("Đã hủy giữ chỗ"), onError: toastError })}
            className="lg:h-11"
          >
            Hủy giữ chỗ
          </Button>
        </div>
      </div>
      <PatientDialog
        open={adding}
        onOpenChange={setAdding}
        hasSelf={items.some(({ relation }) => relation === "self")}
        defaultName={me?.full_name}
        onSaved={({ id }) => setPickedId(id)}
      />
      <LoginDialog open={login} onOpenChange={setLogin} onSuccess={() => setLogin(false)} expired />
    </section>
  );
}
