"use client";

import { ArrowLeft, ArrowRight, MapPin, UsersRound, Wallet } from "lucide-react";
import type { ReactNode } from "react";
import type { DoctorBrief, Hold, SlotRef } from "@/lib/api/types";
import { formatDayMonth, formatMoney, formatTime, formatWeekday } from "@/lib/format";
import { BookingSummary } from "@/components/domain/appointment";
import { DoctorBanner } from "@/components/domain/doctor-card";
import { HoldCountdown } from "@/components/domain/hold-countdown";
import { Button } from "@/components/ui/button";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/states";
import { feeRangeText } from "./fee-range";
import { BookingError } from "./hold-ui";
import { ActionBar, StepCard } from "./layout";
import { useDepartmentDoctors, useDoctor, useHospital, useIsDesktop } from "./queries";
import { SlotPicker, type PickedSlot } from "./slot-picker";

interface StepSlotProps {
  doctorId: string | null;
  departmentId: string | null;
  date: string | null;
  /** Giờ đang chọn: của giữ chỗ hiện tại, hoặc giờ có sẵn trên đường dẫn mà chưa giữ. */
  selected: string | null;
  /** Bác sĩ của giờ đang chọn mà chưa giữ, khi chọn "bác sĩ nào cũng được". */
  selectedDoctorId: string | null;
  /** Giữ chỗ khớp với bác sĩ/khoa đang chọn. */
  hold: Hold | null;
  /** Lời nhắc phía trên, ví dụ vừa bị đưa về từ bước 3 vì chưa giữ giờ. */
  notice?: ReactNode;
  error: unknown;
  pending: string | null;
  releasing: boolean;
  onDate: (date: string) => void;
  onSelect: (slot: PickedSlot) => void;
  onSuggestion: (slot: SlotRef) => void;
  onRelease: () => void;
  onBack: () => void;
  onNext: () => void;
}

function AnyDoctorBanner({ name, count, fees }: { name: string; count: number; fees: string | null }) {
  return (
    <div className="flex items-center gap-4 rounded-md bg-teal-50 p-4 sm:gap-5 sm:p-5">
      <span aria-hidden className="flex size-14 shrink-0 items-center justify-center rounded-full bg-surface text-teal-700 shadow-xs sm:size-18">
        <UsersRound className="size-7" strokeWidth={1.75} />
      </span>
      <div className="min-w-0">
        <p className="text-xl font-semibold">Khoa {name}, bác sĩ nào cũng được</p>
        <p className="mt-1 flex items-start gap-2 text-sm text-ink-muted">
          <MapPin aria-hidden className="mt-0.5 size-4 shrink-0" />
          Giờ trống gộp của {count} bác sĩ. Chọn giờ xong, bác sĩ khám cho bạn hiện ở phần thông tin lịch hẹn.
        </p>
        {fees && (
          <p className="mt-1 flex items-start gap-2 text-sm font-medium" data-testid="fee-range">
            <Wallet aria-hidden className="mt-0.5 size-4 shrink-0" />
            {fees}
          </p>
        )}
      </div>
    </div>
  );
}

export function StepSlot(props: StepSlotProps) {
  const { doctorId, departmentId, date, selected, selectedDoctorId, hold, notice, error, pending, releasing } = props;
  const isDesktop = useIsDesktop();
  const hospital = useHospital();
  const doctor = useDoctor(doctorId);
  const team = useDepartmentDoctors(doctorId ? null : departmentId);
  const source = doctorId ? doctor : team;
  const doctors = team.data?.items ?? [];

  if (source.isPending) {
    return (
      <LoadingRegion className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_24rem]">
        <Skeleton className="h-[34rem] rounded-lg" />
        <Skeleton className="hidden h-96 rounded-lg lg:block" />
      </LoadingRegion>
    );
  }
  if (!source.data) {
    return (
      <ErrorState
        error={source.error}
        onRetry={() => void source.refetch()}
        retrying={source.isFetching}
        action={<Button onClick={props.onBack}>Chọn bác sĩ khác</Button>}
      />
    );
  }

  const shownDoctor: DoctorBrief | null = hold?.doctor ?? doctor.data ?? doctors.find(({ id }) => id === selectedDoctorId) ?? null;
  const hasTime = selected !== null;
  const nextLabel = hold ? "Chọn người khám" : "Giữ giờ này và tiếp tục";
  const policies = hospital?.policies;

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_24rem]">
      <StepCard>
        <div className="flex flex-col gap-6">
          {notice}
          {doctor.data ? (
            <DoctorBanner doctor={doctor.data} yearsExperience={doctor.data.years_experience} />
          ) : (
            <AnyDoctorBanner name={doctors[0]?.department.name ?? ""} count={doctors.length} fees={feeRangeText(doctors)} />
          )}
          {Boolean(error) && <BookingError error={error} onPickSlot={props.onSuggestion} />}
          <SlotPicker doctorIds={doctorId ? [doctorId] : doctors.map(({ id }) => id)} date={date} onDateChange={props.onDate} value={selected} pending={pending} onSelect={props.onSelect} />
        </div>
      </StepCard>

      {isDesktop ? (
        <BookingSummary doctor={shownDoctor} startsAt={selected} fee={hold?.fee} className="sticky top-24">
          {hold && <HoldCountdown expiresAt={hold.expires_at} />}
          <Button size="lg" fullWidth disabled={!hasTime} loading={pending !== null} onClick={props.onNext} data-testid="to-step-3">
            {hasTime ? nextLabel : "Chọn giờ để tiếp tục"}
            {hasTime && pending === null && <ArrowRight aria-hidden />}
          </Button>
          <div className="flex justify-center gap-2">
            <Button variant="ghost" onClick={props.onBack}>
              Quay lại chọn bác sĩ
            </Button>
            {hold && (
              <Button variant="ghost" loading={releasing} onClick={props.onRelease} className="text-ink-muted">
                Bỏ giữ giờ này
              </Button>
            )}
          </div>
          {policies && (
            <p className="text-13 text-ink-muted">
              Bạn có thể đổi lịch tối đa {policies.max_reschedules} lần, hủy miễn phí trước giờ khám {policies.change_cancel_min_hours} tiếng.
            </p>
          )}
        </BookingSummary>
      ) : (
        <ActionBar className="flex-col items-stretch gap-2">
          {hold ? (
            <div className="flex items-center gap-2">
              <HoldCountdown
                expiresAt={hold.expires_at}
                prefix={`${formatTime(hold.starts_at)} · ${formatWeekday(hold.starts_at, "short")} ${formatDayMonth(hold.starts_at)}`}
                className="min-w-0 flex-1 py-2"
              />
              <Button variant="ghost" loading={releasing} onClick={props.onRelease} className="px-3">
                Bỏ
              </Button>
            </div>
          ) : (
            <p className="text-center text-13 text-ink-muted">
              {selected ? `Đang chọn ${formatTime(selected)} ${formatWeekday(selected)} ${formatDayMonth(selected)}` : "Chạm một giờ còn trống để giữ chỗ"}
            </p>
          )}
          {/* Chọn sẵn một bác sĩ thì tên và phí đã nằm ở đầu trang. */}
          {!doctorId && shownDoctor && (
            <p className="text-center text-13">
              {shownDoctor.display_name} · Phí khám <strong className="font-semibold">{formatMoney(hold?.fee ?? shownDoctor.fee)}</strong>
            </p>
          )}
          <div className="flex gap-2.5">
            <Button variant="secondary" size="lg" onClick={props.onBack} aria-label="Quay lại chọn bác sĩ" className="px-4">
              <ArrowLeft aria-hidden />
            </Button>
            <Button size="lg" disabled={!hasTime} loading={pending !== null} onClick={props.onNext} className="flex-1" data-testid="to-step-3">
              {nextLabel}
            </Button>
          </div>
        </ActionBar>
      )}
    </div>
  );
}
