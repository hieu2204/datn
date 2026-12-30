"use client";

import { CircleCheck, History, Keyboard, MapPin, QrCode, ScanLine, SearchX, TriangleAlert, Users } from "lucide-react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRef, useState } from "react";
import { DoctorAvatar } from "@/components/domain/doctor-card";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { InfoList } from "@/components/ui/info-list";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api/client";
import { isApiError } from "@/lib/api/error";
import type { StaffAppointment } from "@/lib/api/types";
import { errorMessage } from "@/lib/errors";
import { formatDayMonth, formatTime } from "@/lib/format";
import { QuickActions } from "./actions";
import { QrScanner } from "./qr-scanner";
import { LiveStatus, PatientCell, personFacts } from "./cells";
import { STAFF_KEY, useQueue } from "./queries";

type Outcome = { kind: "checked_in"; appointment: StaffAppointment } | { kind: "found"; q: string; items: StaffAppointment[] };

const QR_PREFIX = /^antam:/i;
const BOOKING_CODE = /^bk-\d{8}-\d+$/i;

/** Máy quét gõ mã QR rồi Enter; người gõ tay thì nhập mã lịch, số điện thoại hoặc họ tên. */
async function submitCheckIn(text: string): Promise<Outcome> {
  if (QR_PREFIX.test(text)) {
    return { kind: "checked_in", appointment: await api.post("/staff/check-in", { body: { qr_token: text.replace(QR_PREFIX, "") } }) };
  }
  if (BOOKING_CODE.test(text)) {
    return { kind: "checked_in", appointment: await api.post("/staff/check-in", { body: { code: text.toUpperCase() } }) };
  }
  const { items } = await api.post("/staff/appointments/search", { body: { q: text } });
  return { kind: "found", q: text, items };
}

export function CheckIn() {
  const client = useQueryClient();
  const input = useRef<HTMLInputElement>(null);
  const [text, setText] = useState("");
  const [recent, setRecent] = useState<StaffAppointment[]>([]);
  const remember = (appointment: StaffAppointment) => setRecent((list) => [appointment, ...list.filter(({ code }) => code !== appointment.code)].slice(0, 6));

  const mutation = useMutation({
    mutationFn: submitCheckIn,
    onSuccess: (outcome) => {
      setText("");
      if (outcome.kind === "checked_in") remember(outcome.appointment);
    },
    onSettled: () => {
      void client.invalidateQueries({ queryKey: STAFF_KEY });
      // Ô nhập luôn sẵn sàng cho lượt quét kế tiếp.
      requestAnimationFrame(() => input.current?.select());
    },
  });

  return (
    <>
      <PageHeader title="Check-in" icon={QrCode} tone="teal" description="Quét mã QR trong thư xác nhận hoặc ứng dụng của bệnh nhân" />
      <div className="mt-6 grid grid-cols-1 items-start gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
        <div className="flex flex-col gap-5">
          <Card radius="lg" padding="none" className="overflow-hidden">
            <div className="flex items-center gap-5 bg-cta p-6 text-on-dark">
              <span aria-hidden className="relative flex size-20 shrink-0 items-center justify-center overflow-hidden rounded-16 border border-on-dark/25 bg-on-dark/10">
                <QrCode className="size-11" strokeWidth={1.5} />
                <ScanLine className="absolute size-18 animate-pulse text-teal-300" strokeWidth={1} />
              </span>
              <div>
                <h2 className="text-xl font-semibold">Sẵn sàng quét</h2>
                <p className="mt-1 text-sm text-on-dark-muted">Dùng máy quét tại quầy hoặc camera. Bệnh nhân không có mã thì nhập tay bên dưới.</p>
              </div>
            </div>
            <form
              className="flex flex-col gap-4 p-6"
              onSubmit={(event) => {
                event.preventDefault();
                const value = text.trim();
                if (value && !mutation.isPending) mutation.mutate(value);
              }}
            >
              <Field label="Mã QR, mã lịch hẹn, số điện thoại hoặc họ tên" hint="Mã lịch có dạng BK-20261215-0042">
                <Input
                  ref={input}
                  autoFocus
                  data-testid="checkin-input"
                  icon={<Keyboard />}
                  value={text}
                  maxLength={100}
                  autoComplete="off"
                  spellCheck={false}
                  onChange={(event) => setText(event.target.value)}
                  className="h-13 text-lg tabular-nums lg:text-lg"
                />
              </Field>
              <Button type="submit" size="lg" fullWidth data-testid="checkin-submit" loading={mutation.isPending} disabled={!text.trim()}>
                Check-in
              </Button>
              <QrScanner accept={QR_PREFIX} disabled={mutation.isPending} onFound={(value) => mutation.mutate(value)} />
              <p className="text-13 text-ink-muted">Máy quét ra chữ lạ? Chuyển bộ gõ sang tiếng Anh rồi quét lại.</p>
            </form>
          </Card>
          {recent.length > 0 && (
            <Card radius="lg">
              <CardHeader title="Vừa check-in" action={<History aria-hidden className="mt-1 size-5 text-ink-muted" />} />
              <ul className="divide-y divide-line">
                {recent.map((item) => (
                  <li key={item.code} className="flex items-center justify-between gap-4 py-2.5 first:pt-0 last:pb-0">
                    <PatientCell patient={item.patient} detail={`Hẹn ${formatTime(item.starts_at)} · ${item.doctor.display_name}`} />
                    {item.checked_in_at && <time className="text-sm font-medium tabular-nums">{formatTime(item.checked_in_at)}</time>}
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </div>

        <div aria-live="polite">
          {mutation.isError ? (
            <Failure error={mutation.error} />
          ) : mutation.data?.kind === "checked_in" ? (
            <Success key={mutation.data.appointment.code} appointment={mutation.data.appointment} />
          ) : mutation.data ? (
            <Found q={mutation.data.q} items={mutation.data.items} onDone={remember} />
          ) : (
            <Card radius="lg" padding="lg" tone="subtle" className="border-line">
              <h2 className="text-lg font-semibold">Sau khi quét</h2>
              <ol className="mt-4 flex flex-col gap-5">
                {[
                  ["Hệ thống kiểm tra lịch", "Đúng ngày hẹn, chưa hủy và chưa quá hạn check-in."],
                  ["Lịch chuyển sang “Đã đến”", "Bác sĩ thấy ngay bệnh nhân trong danh sách của mình."],
                  ["Mời bệnh nhân tới phòng khám", "Số phòng và số người đang đợi hiện ở đây."],
                ].map(([title, description], index) => (
                  <li key={title} className="flex gap-4">
                    <span aria-hidden className="flex size-9 shrink-0 items-center justify-center rounded-full bg-surface font-semibold text-teal-700 shadow-xs">
                      {index + 1}
                    </span>
                    <span>
                      <span className="block font-medium">{title}</span>
                      <span className="block text-sm text-ink-muted">{description}</span>
                    </span>
                  </li>
                ))}
              </ol>
            </Card>
          )}
        </div>
      </div>
    </>
  );
}

function Success({ appointment }: { appointment: StaffAppointment }) {
  const { patient, doctor } = appointment;
  const queue = useQueue();
  const room = queue.data?.items.find((item) => item.doctor.id === doctor.id);
  const ahead = room ? room.waiting.findIndex((item) => item.code === appointment.code) : -1;
  return (
    <Card radius="lg" padding="none" data-testid="checkin-result" className="animate-pop-in overflow-hidden shadow-md">
      <div className="flex items-center gap-4 bg-success-bg p-6">
        <span aria-hidden className="flex size-14 shrink-0 items-center justify-center rounded-full bg-success text-on-primary">
          <CircleCheck className="size-7" />
        </span>
        <div className="min-w-0">
          <p className="font-medium text-success">Check-in thành công</p>
          <h2 className="text-2xl font-bold">{patient.full_name}</h2>
          <p className="text-sm text-ink-muted">{personFacts(patient)}</p>
        </div>
      </div>
      <div className="p-6">
        <div className="flex items-center gap-4 rounded-16 bg-primary-50 p-4">
          <DoctorAvatar doctor={doctor} size="lg" />
          <div className="min-w-0">
            <p className="text-sm text-ink-muted">Mời bệnh nhân tới</p>
            <p className="flex items-start gap-2 text-xl font-semibold text-primary-700">
              <MapPin aria-hidden className="mt-1 size-5 shrink-0" />
              {doctor.room}
            </p>
            <p className="text-sm">
              {doctor.display_name} · {doctor.department.name}
            </p>
          </div>
        </div>
        <InfoList
          className="mt-5"
          items={[
            { label: "Mã lịch", value: <span className="tabular-nums">{appointment.code}</span> },
            { label: "Giờ hẹn", value: formatTime(appointment.starts_at) },
            { label: "Giờ đến", value: appointment.checked_in_at && formatTime(appointment.checked_in_at) },
            { label: "BHYT", value: appointment.use_bhyt ? (patient.bhyt_masked ?? "Có dùng, chưa có số thẻ") : "Không dùng" },
            { icon: Users, label: "Đợi phía trước", value: ahead >= 0 ? (ahead === 0 ? "Không có ai" : `${ahead} người`) : null },
          ]}
        />
        <div className="mt-6 flex flex-wrap gap-2.5">
          <Button variant="secondary" asChild>
            <Link href="/le-tan/hang-doi">Xem hàng đợi</Link>
          </Button>
        </div>
      </div>
    </Card>
  );
}

const advice: Record<string, string> = {
  NOT_FOUND: "Kiểm tra lại mã, hoặc tìm theo số điện thoại hay họ tên của bệnh nhân.",
  CHECKIN_WRONG_DAY: "Muốn khám hôm nay thì tìm mã lịch ở trang Tiếp nhận hôm nay rồi bấm Đổi giờ.",
  CHECKIN_TOO_LATE: "Lịch sẽ chuyển sang “Vắng mặt”. Bạn có thể đặt giúp một giờ mới.",
  INVALID_STATE: "Lịch này đã check-in, đã khám xong hoặc đã hủy. Tìm theo mã lịch ở trang Tiếp nhận để xem trạng thái.",
};

function Failure({ error }: { error: unknown }) {
  const code = isApiError(error) ? error.code : "";
  return (
    <Card radius="lg" padding="lg" role="alert" className="animate-pop-in">
      <span aria-hidden className="flex size-14 items-center justify-center rounded-16 bg-danger-bg text-danger">
        <TriangleAlert className="size-7" />
      </span>
      <h2 className="mt-4 text-xl font-semibold">Chưa check-in được</h2>
      <p className="mt-1.5">{code === "NOT_FOUND" ? "Không có lịch hẹn nào khớp với mã này." : errorMessage(error)}</p>
      {advice[code] && <p className="mt-1.5 text-sm text-ink-muted">{advice[code]}</p>}
      {code === "CHECKIN_WRONG_DAY" && (
        <Button asChild variant="secondary" className="mt-5">
          <Link href="/le-tan">Mở Tiếp nhận hôm nay</Link>
        </Button>
      )}
      {code === "CHECKIN_TOO_LATE" && (
        <Button asChild variant="secondary" className="mt-5">
          <Link href="/le-tan/dat-ho">Đặt lịch hộ</Link>
        </Button>
      )}
    </Card>
  );
}

function Found({ q, items, onDone }: { q: string; items: StaffAppointment[]; onDone: (appointment: StaffAppointment) => void }) {
  const [done, setDone] = useState<StaffAppointment | null>(null);
  if (done) return <Success appointment={done} />;
  return (
    <Card radius="lg">
      <CardHeader title={items.length > 0 ? `${items.length} lịch hẹn khớp “${q}”` : `Không có lịch nào khớp “${q}”`} description={items.length > 0 ? "Chọn đúng người rồi bấm Check-in" : undefined} />
      {items.length === 0 ? (
        <p className="flex items-start gap-3 text-sm text-ink-muted">
          <SearchX aria-hidden className="size-5 shrink-0" />
          Thử số điện thoại đầy đủ, hoặc đặt lịch mới cho bệnh nhân tại quầy.
        </p>
      ) : (
        <ul className="divide-y divide-line">
          {items.map((item) => {
            const allowed = item.allowed_actions.includes("check_in");
            return (
              <li key={item.code} className="flex flex-wrap items-center justify-between gap-3 py-3.5 first:pt-0 last:pb-0">
                <PatientCell patient={item.patient} detail={`${item.patient.phone_masked ?? "Chưa có số điện thoại"} · ${formatDayMonth(item.starts_at)} ${formatTime(item.starts_at)} · ${item.doctor.display_name}`} />
                {allowed ? (
                  <QuickActions
                    appointment={item}
                    onDone={(updated) => {
                      setDone(updated);
                      onDone(updated);
                    }}
                  />
                ) : (
                  <LiveStatus appointment={item} />
                )}
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}
