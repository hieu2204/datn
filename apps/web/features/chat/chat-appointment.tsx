"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useCallback, useState } from "react";
import { api, isApiError } from "@/lib/api/client";
import type { Appointment, Hold, SlotRef } from "@/lib/api/types";
import { formatDateLong, formatTime } from "@/lib/format";
import { AppointmentCard } from "@/components/domain/appointment";
import { HoldCountdown } from "@/components/domain/hold-countdown";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { toast } from "@/components/ui/toast";
import { CancelAppointment } from "@/features/account/cancel-dialog";
import { appointmentKey, useAppointment } from "@/features/booking/booking-success";
import { BookingError, HoldAlarm } from "@/features/booking/hold-ui";
import { useCreateHold, useCurrentHold, useRefreshAfterBooking, useReleaseHold } from "@/features/booking/queries";
import { dateOf, SlotPicker, type PickedSlot } from "@/features/booking/slot-picker";

const moment = (startsAt: string) => `${formatTime(startsAt)}, ${formatDateLong(startsAt)}`;
const isHold = (value: unknown): value is Hold => typeof value === "object" && value !== null && "hold_id" in value;

/** Chọn giờ mới, giữ chỗ rồi xác nhận, không rời khỏi trò chuyện. Trợ lý không tham gia bước nào. */
function RescheduleBody({ appointment, onDone }: { appointment: Appointment; onDone: () => void }) {
  const { code, doctor } = appointment;
  const client = useQueryClient();
  const current = useCurrentHold().data?.hold ?? null;
  const hold = current?.for_appointment_code === code ? current : null;
  const createHold = useCreateHold();
  const refresh = useRefreshAfterBooking();
  const [date, setDate] = useState<string | null>(null);
  const [pending, setPending] = useState<string | null>(null);
  const [slotError, setSlotError] = useState<unknown>(null);
  const [other, setOther] = useState<PickedSlot | null>(null);
  const [expiredId, setExpiredId] = useState<string | null>(null);
  const expired = hold !== null && expiredId === hold.hold_id;

  const move = useMutation({
    mutationFn: (holdId: string) => api.post("/appointments/{code}/reschedule", { params: { code }, body: { hold_id: holdId } }),
    onSuccess: (updated) => {
      toast.success("Đã đổi lịch", { description: `${moment(updated.starts_at)}. Mã lịch ${code} giữ nguyên.` });
      client.setQueryData(appointmentKey(code), updated);
      refresh();
      onDone();
    },
    onError: (error, holdId) => {
      if (isApiError(error, "HOLD_EXPIRED")) setExpiredId(holdId);
      // Lịch đã đổi trạng thái ở nơi khác: tải lại để thẻ hiện đúng.
      if (isApiError(error, "TOO_LATE", "MAX_RESCHEDULES", "INVALID_STATE")) void client.invalidateQueries({ queryKey: appointmentKey(code) });
    },
  });

  async function requestHold(slot: PickedSlot, replace: boolean) {
    setSlotError(null);
    setOther(null);
    move.reset();
    setPending(slot.startsAt);
    setDate(dateOf(slot.startsAt));
    try {
      await createHold.mutateAsync({ doctor_id: slot.doctorId, starts_at: slot.startsAt, replace, for_appointment_code: code });
      setExpiredId(null);
    } catch (error) {
      // Đang giữ một giờ cho việc khác: hỏi trước, không tự bỏ.
      if (isApiError(error, "HOLD_EXISTS") && isHold(error.details.hold)) setOther(slot);
      else setSlotError(error);
    } finally {
      setPending(null);
    }
  }

  const holdId = hold?.hold_id;
  const onExpire = useCallback(() => holdId && setExpiredId(holdId), [holdId]);
  const error = (isApiError(move.error, "HOLD_EXPIRED") ? null : move.error) ?? slotError;

  return (
    <div className="flex flex-col gap-4">
      {hold && !move.isSuccess && <HoldAlarm hold={hold} onExpire={onExpire} />}
      {expired && <Alert tone="warning">Đã hết thời gian giữ chỗ. Bạn chọn lại một giờ.</Alert>}
      {other && (
        <Alert
          tone="warning"
          action={
            <Button size="sm" variant="secondary" loading={createHold.isPending} onClick={() => void requestHold(other, true)}>
              Chuyển sang giờ mới
            </Button>
          }
        >
          Bạn đang giữ một giờ khác. Chuyển sang giờ {moment(other.startsAt)} thì giờ kia được nhả.
        </Alert>
      )}
      {Boolean(error) && <BookingError error={error} onPickSlot={(slot: SlotRef) => void requestHold({ doctorId: slot.doctor_id, startsAt: slot.starts_at }, hold !== null)} />}
      <SlotPicker
        doctorIds={[doctor.id]}
        // Mở ở ngày đang khám: người đổi lịch thường chỉ dời giờ, và tránh chọn nhầm giờ sát hôm nay.
        date={date ?? dateOf(hold?.starts_at ?? appointment.starts_at)}
        onDateChange={setDate}
        value={pending ?? (expired ? null : (hold?.starts_at ?? null))}
        pending={pending}
        onSelect={(slot) => void requestHold(slot, hold !== null)}
      />
      <div className="sticky bottom-0 -mx-5 -mb-5 flex flex-col gap-3 border-t border-line bg-surface px-5 py-4 sm:-mx-6 sm:px-6">
        <p className="text-sm">
          <span className="text-ink-muted">Giờ cũ: </span>
          {moment(appointment.starts_at)}
          <br />
          <span className="text-ink-muted">Giờ mới: </span>
          <span className="font-semibold">{hold && !expired ? moment(hold.starts_at) : "chưa chọn"}</span>
        </p>
        {hold && !expired && <HoldCountdown expiresAt={hold.expires_at} />}
        <Button size="lg" disabled={!hold || expired} loading={move.isPending || pending !== null} onClick={() => hold && move.mutate(hold.hold_id)} data-testid="confirm-reschedule">
          Xác nhận đổi lịch
        </Button>
      </div>
    </div>
  );
}

function RescheduleInChat({ appointment }: { appointment: Appointment }) {
  const [open, setOpen] = useState(false);
  const current = useCurrentHold().data?.hold ?? null;
  const releaseHold = useReleaseHold();
  const { code, doctor, max_reschedules: max, reschedule_count: count } = appointment;

  function change(next: boolean) {
    setOpen(next);
    // Đóng hộp mà chưa xác nhận: trả giờ đang giữ cho người khác.
    if (!next && current?.for_appointment_code === code) releaseHold.mutate(current.hold_id);
  }

  return (
    <Dialog
      open={open}
      onOpenChange={change}
      size="md"
      title="Đổi giờ khám"
      description={`${doctor.display_name} · ${code}. ${appointment.needs_action_reason ? "Lần đổi này không tính vào số lần đổi." : `Bạn còn đổi được ${max - count} lần.`}`}
      data-testid="chat-reschedule"
      trigger={
        <Button size="sm" variant="ghost" className="max-lg:h-11" data-testid="ai-appointment-reschedule">
          Đổi lịch
        </Button>
      }
    >
      <RescheduleBody appointment={appointment} onDone={() => setOpen(false)} />
    </Dialog>
  );
}

/** Thẻ lịch trong chat: đọc trạng thái mới nhất, vì tin nhắn chỉ lưu bản chụp lúc trả lời. */
export function ChatAppointment({ snapshot }: { snapshot: Appointment }) {
  const appointment = useAppointment(snapshot.code).data ?? snapshot;
  return (
    <AppointmentCard
      appointment={appointment}
      actions={
        <>
          <Button size="sm" variant="secondary" asChild className="max-lg:h-11">
            <Link href={`/tai-khoan/lich-hen/${appointment.code}`}>Chi tiết</Link>
          </Button>
          {appointment.can_reschedule && <RescheduleInChat appointment={appointment} />}
          {appointment.can_cancel && <CancelAppointment appointment={appointment} />}
        </>
      }
    />
  );
}
