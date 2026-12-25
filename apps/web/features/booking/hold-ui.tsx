"use client";

import { AlarmClockOff, ArrowRight, CalendarClock, Phone } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, type ReactNode } from "react";
import { isApiError } from "@/lib/api/error";
import type { Hold, SlotRef } from "@/lib/api/types";
import { useServerNow } from "@/lib/clock";
import { cn } from "@/lib/cn";
import { errorMessage } from "@/lib/errors";
import { formatDateLong, formatDayMonth, formatTime, formatWeekday } from "@/lib/format";
import { HOTLINE, telHref } from "@/lib/site";
import { DoctorAvatar } from "@/components/domain/doctor-card";
import { HoldCountdown } from "@/components/domain/hold-countdown";
import { SlotChips } from "@/components/domain/slot-grid";
import { Alert, type AlertTone } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { toast } from "@/components/ui/toast";

export const holdMoment = (startsAt: string) => `${formatTime(startsAt)} ${formatWeekday(startsAt)} ${formatDayMonth(startsAt)}`;

/** Báo bằng thông báo nổi ở mốc 2 phút, 1 phút và gọi `onExpire` đúng một lần khi hết giờ. Không vẽ gì. */
export function HoldAlarm({ hold, onExpire }: { hold: Hold; onExpire: () => void }) {
  const now = useServerNow();
  const seconds = now === null ? null : Math.ceil((Date.parse(hold.expires_at) - now) / 1000);
  const stage = seconds === null || seconds > 120 ? 0 : seconds > 60 ? 1 : seconds > 0 ? 2 : 3;
  const last = useRef({ id: "", stage: 0 });
  useEffect(() => {
    const previous = last.current.id === hold.hold_id ? last.current.stage : 0;
    if (stage <= previous) return;
    last.current = { id: hold.hold_id, stage };
    const id = `hold-${hold.hold_id}`;
    if (stage === 3) {
      toast.dismiss(id);
      onExpire();
    } else {
      toast.warning(stage === 1 ? "Còn 2 phút giữ chỗ" : "Còn 1 phút giữ chỗ", {
        id,
        description: "Hãy hoàn tất đặt lịch trước khi hết giờ.",
      });
    }
  }, [stage, hold.hold_id, onExpire]);
  return null;
}

/** Dải đếm ngược ngay dưới thanh menu ở bước 3, 4: xanh khi còn nhiều, cam từ 5 phút cuối. */
export function HoldBar({ hold }: { hold: Hold }) {
  const now = useServerNow();
  const relaxed = now === null || Date.parse(hold.expires_at) - now > 5 * 60_000;
  return (
    <div className={cn("sticky top-16 z-30 border-b border-line transition-colors lg:top-17", relaxed ? "bg-primary-50" : "bg-warning-bg")}>
      <HoldCountdown expiresAt={hold.expires_at} className={cn("container-page justify-center rounded-none py-2.5 font-medium", relaxed && "bg-transparent text-primary-700")} />
    </div>
  );
}

function HoldLine({ label, startsAt, doctor, muted = false }: { label: string; startsAt: string; doctor: string; muted?: boolean }) {
  return (
    <div className={cn("rounded-md border p-4", muted ? "border-line bg-subtle" : "border-primary-200 bg-primary-50")}>
      <p className="text-13 text-ink-muted">{label}</p>
      <p className="mt-0.5 font-semibold">
        {formatTime(startsAt)} · {formatDateLong(startsAt)}
      </p>
      <p className="text-sm text-ink-muted">{doctor}</p>
    </div>
  );
}

interface HoldExistsDialogProps {
  /** Giữ chỗ đang có, lấy từ `HOLD_EXISTS`. */
  hold: Hold | null;
  wanted: { startsAt: string; doctorName: string } | null;
  pending: boolean;
  onReplace: () => void;
  onKeep: () => void;
  onClose: () => void;
}

export function HoldExistsDialog({ hold, wanted, pending, onReplace, onKeep, onClose }: HoldExistsDialogProps) {
  const isReschedule = Boolean(hold?.for_appointment_code);
  return (
    <Dialog
      open={hold !== null}
      onOpenChange={(open) => !open && onClose()}
      dismissible={!pending}
      title="Bạn đang giữ một giờ khác"
      description="Mỗi tài khoản giữ được một giờ khám tại một thời điểm."
      data-testid="hold-exists"
      footer={
        <>
          <Button variant="secondary" disabled={pending} onClick={onKeep}>
            {isReschedule ? "Quay lại" : "Tiếp tục với giờ đang giữ"}
          </Button>
          <Button loading={pending} onClick={onReplace}>
            Chuyển sang giờ mới
          </Button>
        </>
      }
    >
      {hold && (
        <div className="flex flex-col gap-3">
          <HoldLine label={isReschedule ? `Đang giữ để đổi lịch ${hold.for_appointment_code}` : "Đang giữ"} startsAt={hold.starts_at} doctor={hold.doctor.display_name} muted />
          {wanted && <HoldLine label="Giờ bạn vừa chọn" startsAt={wanted.startsAt} doctor={wanted.doctorName} />}
          <HoldCountdown expiresAt={hold.expires_at} appearance="badge" className="self-start" />
        </div>
      )}
    </Dialog>
  );
}

interface HoldExpiredDialogProps {
  hold: Hold | null;
  pending: boolean;
  error?: unknown;
  onRenew: () => void;
  onPickAnother: () => void;
}

export function HoldExpiredDialog({ hold, pending, error, onRenew, onPickAnother }: HoldExpiredDialogProps) {
  return (
    <Dialog
      open={hold !== null}
      onOpenChange={(open) => !open && onPickAnother()}
      dismissible={!pending}
      title="Đã hết thời gian giữ chỗ"
      description="Thông tin bạn đã nhập vẫn còn. Nếu giờ này chưa ai lấy, bạn giữ lại được ngay."
      data-testid="hold-expired"
      footer={
        <>
          <Button variant="secondary" disabled={pending} onClick={onPickAnother}>
            Chọn giờ khác
          </Button>
          <Button loading={pending} onClick={onRenew}>
            Giữ lại giờ {hold && formatTime(hold.starts_at)}
          </Button>
        </>
      }
    >
      {hold && (
        <div className="flex flex-col gap-3">
          <div className="flex items-center gap-4 rounded-md bg-subtle p-4">
            <span aria-hidden className="flex size-11 shrink-0 items-center justify-center rounded-md bg-warning-bg text-warning">
              <AlarmClockOff className="size-5.5" />
            </span>
            <p className="text-sm">
              <span className="block font-semibold">
                {formatTime(hold.starts_at)} · {formatDateLong(hold.starts_at)}
              </span>
              <span className="text-ink-muted">{hold.doctor.display_name}</span>
            </p>
          </div>
          {Boolean(error) && <Alert tone="danger">{errorMessage(error)}</Alert>}
        </div>
      )}
    </Dialog>
  );
}

/** Đang có giữ chỗ dở dang khi mới vào trang đặt lịch. */
export function ResumeHold({ hold, onResume, onRelease, releasing }: { hold: Hold; onResume: () => void; onRelease: () => void; releasing: boolean }) {
  return (
    <section aria-label="Giữ chỗ đang dở" className="mb-6 flex animate-fade-in flex-col gap-4 rounded-lg border border-primary-200 bg-surface p-4 shadow-md sm:flex-row sm:items-center sm:p-5">
      <DoctorAvatar doctor={hold.doctor} size="md" />
      <div className="min-w-0 flex-1">
        <p className="flex flex-wrap items-center gap-x-3 gap-y-1 font-semibold">
          Bạn đang giữ {holdMoment(hold.starts_at)}
          <HoldCountdown expiresAt={hold.expires_at} appearance="badge" />
        </p>
        <p className="mt-0.5 text-sm text-ink-muted">
          {hold.doctor.display_name} · Khoa {hold.doctor.department.name}
        </p>
      </div>
      <div className="flex gap-2.5 *:flex-1 sm:*:flex-none">
        <Button variant="secondary" loading={releasing} onClick={onRelease}>
          Bỏ giữ chỗ
        </Button>
        <Button onClick={onResume}>
          Tiếp tục
          <ArrowRight aria-hidden />
        </Button>
      </div>
    </section>
  );
}

const titles: Record<string, { title: string; tone: AlertTone }> = {
  SLOT_TAKEN: { title: "Giờ này vừa có người đặt", tone: "warning" },
  SLOT_UNAVAILABLE: { title: "Giờ này không còn nhận đặt", tone: "warning" },
  LIMIT_UPCOMING: { title: "Bạn đã đủ số lịch sắp tới", tone: "warning" },
  ACCOUNT_LOCKED: { title: "Tài khoản đang tạm khóa đặt lịch", tone: "danger" },
  PATIENT_BUSY: { title: "Người khám đã có lịch trùng giờ", tone: "warning" },
  RATE_LIMITED: { title: "Hãy chờ một chút", tone: "warning" },
};

interface BookingErrorProps {
  error: unknown;
  /** Bấm một giờ gợi ý của `SLOT_TAKEN`. */
  onPickSlot?: (slot: SlotRef) => void;
  onChangeTime?: () => void;
  onChangePatient?: () => void;
  className?: string;
}

const isSlotRef = (value: unknown): value is SlotRef => typeof value === "object" && value !== null && "starts_at" in value && "time" in value && "doctor_id" in value;

/** Một chỗ cho mọi lỗi nghiệp vụ khi giữ, xác nhận và đổi lịch: nói rõ chuyện gì và đưa lối đi tiếp. */
export function BookingError({ error, onPickSlot, onChangeTime, onChangePatient, className }: BookingErrorProps) {
  const code = isApiError(error) ? error.code : "";
  const { title, tone } = titles[code] ?? { title: "Chưa thực hiện được", tone: "danger" as const };
  const raw = isApiError(error, "SLOT_TAKEN") ? error.details.suggestions : null;
  const suggestions = Array.isArray(raw) ? raw.filter(isSlotRef) : [];
  const otherDay = suggestions.some((slot) => formatDayMonth(slot.starts_at) !== formatDayMonth(suggestions[0]?.starts_at ?? slot.starts_at));

  const actions: ReactNode[] = [];
  if (code === "LIMIT_UPCOMING" || code === "ACCOUNT_LOCKED") {
    actions.push(
      <Button key="mine" size="sm" variant="secondary" asChild>
        <Link href="/tai-khoan/lich-hen">Xem lịch của tôi</Link>
      </Button>,
    );
  }
  if (code === "ACCOUNT_LOCKED") {
    actions.push(
      <Button key="call" size="sm" variant="secondary" asChild>
        <a href={telHref(HOTLINE)}>
          <Phone aria-hidden />
          Gọi {HOTLINE}
        </a>
      </Button>,
    );
  }
  if (onChangeTime && ["PATIENT_BUSY", "SLOT_UNAVAILABLE", "SLOT_TAKEN"].includes(code)) {
    actions.push(
      <Button key="time" size="sm" variant="secondary" onClick={onChangeTime}>
        <CalendarClock aria-hidden />
        Chọn giờ khác
      </Button>,
    );
  }
  if (onChangePatient && code === "PATIENT_BUSY") {
    actions.push(
      <Button key="patient" size="sm" variant="secondary" onClick={onChangePatient}>
        Chọn người khám khác
      </Button>,
    );
  }

  return (
    <Alert tone={tone} title={title} className={cn("animate-fade-in", className)} data-testid={code ? `error-${code}` : undefined} action={actions.length > 0 ? actions : undefined}>
      <p>{errorMessage(error)}</p>
      {suggestions.length > 0 && onPickSlot && (
        <div className="mt-3">
          <p className="mb-2 font-medium">Giờ còn trống gần nhất{otherDay ? "" : `, ${formatDateLong(suggestions[0]?.starts_at ?? "")}`}</p>
          <SlotChips slots={otherDay ? suggestions.map((slot) => ({ ...slot, time: `${slot.time} · ${formatDayMonth(slot.starts_at)}` })) : suggestions} onSelect={onPickSlot} />
        </div>
      )}
    </Alert>
  );
}
