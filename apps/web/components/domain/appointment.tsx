import {
  Building2,
  Calendar,
  Check,
  Clock,
  FileText,
  MapPin,
  MessageCircle,
  RefreshCw,
  Shield,
  Stethoscope,
  User,
  Wallet,
} from "lucide-react";
import Link from "next/link";
import { QRCodeSVG } from "qrcode.react";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import {
  formatDate,
  formatDateLong,
  formatDateTime,
  formatMoney,
  formatTime,
  formatTimeRange,
  formatWeekday,
} from "@/lib/format";
import { channelLabels, relationLabels } from "@/lib/labels";
import type { Appointment, DoctorBrief, TimelineItem } from "@/lib/api/types";
import { InfoList } from "@/components/ui/info-list";
import { DoctorAvatar } from "./doctor-card";
import { StatusBadge } from "./status-badge";

/** Ô lịch nhỏ: ngày to, thứ và tháng bên dưới. */
export function DateTile({ value, className }: { value: string; className?: string }) {
  const [day, month] = formatDate(value).split("/");
  return (
    <time dateTime={value} className={cn("flex size-20 shrink-0 flex-col items-center justify-center rounded-md bg-primary-50 text-primary-700", className)}>
      <span className="text-2xl font-bold tabular-nums">{day}</span>
      <span className="text-13 font-medium">
        {formatWeekday(value, "short")} · Th{Number(month)}
      </span>
    </time>
  );
}

const isSelf = (appointment: Appointment) => appointment.patient.relation === "self";

export function patientLabel(patient: Appointment["patient"]): string {
  return `${patient.full_name} (${relationLabels[patient.relation].toLocaleLowerCase("vi")})`;
}

interface AppointmentCardProps {
  appointment: Appointment;
  href?: string;
  /** Các nút Đổi lịch, Hủy lịch, Đánh giá... do trang quyết. */
  actions?: ReactNode;
  as?: "h2" | "h3";
}

export function AppointmentCard({ appointment, href = `/tai-khoan/lich-hen/${appointment.code}`, actions, as: Heading = "h3" }: AppointmentCardProps) {
  const { doctor, code } = appointment;
  return (
    <article className="flex flex-col gap-4 rounded-md border border-line bg-surface p-4 shadow-xs transition-[border-color,box-shadow] duration-(--duration-card) ease-out hover:border-primary-200 hover:shadow-md sm:flex-row sm:items-center sm:p-5">
      <div className="flex min-w-0 flex-1 items-start gap-4 sm:items-center sm:gap-5">
        <DateTile value={appointment.starts_at} />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
            <Heading className="font-semibold">
              <Link href={href} className="rounded-sm hover:text-primary-700">
                {doctor.display_name} · {doctor.department.name}
              </Link>
            </Heading>
            <StatusBadge status={appointment.status} affected={Boolean(appointment.needs_action_reason)} />
          </div>
          <p className="mt-1.5 flex items-start gap-2 text-sm text-ink-muted">
            <Clock aria-hidden className="mt-0.5 size-4 shrink-0" />
            <span>
              <span className="font-medium text-ink">{formatTime(appointment.starts_at)}</span> · {doctor.room}
            </span>
          </p>
          <p className="mt-1 text-sm">
            <span className="text-ink-muted">Người khám: </span>
            {isSelf(appointment) ? appointment.patient.full_name : patientLabel(appointment.patient)}
          </p>
          <p className="mt-1 text-13 text-ink-muted">
            <span data-testid="appointment-code">{code}</span> · {formatMoney(appointment.fee)} · Đã đổi lịch {appointment.reschedule_count}/{appointment.max_reschedules} lần
          </p>
        </div>
      </div>
      {actions && <div className="flex shrink-0 gap-2 *:flex-1 sm:flex-col sm:*:flex-none">{actions}</div>}
    </article>
  );
}

interface BookingSummaryProps {
  title?: string;
  doctor?: DoctorBrief | null;
  startsAt?: string | null;
  patientName?: string | null;
  reason?: string | null;
  useBhyt?: boolean;
  fee?: number;
  /** Đếm ngược giữ chỗ, nút Tiếp tục, ghi chú chính sách. */
  children?: ReactNode;
  className?: string;
}

/** Thẻ "Thông tin lịch hẹn" bên phải luồng đặt lịch; dòng chưa có dữ liệu ghi "Chưa chọn". */
export function BookingSummary({ title = "Thông tin lịch hẹn", doctor, startsAt, patientName, reason, useBhyt, fee, children, className }: BookingSummaryProps) {
  const pending = <span className="font-normal text-ink-muted">Chưa chọn</span>;
  return (
    <section aria-label={title} className={cn("rounded-lg border border-line bg-surface p-5 shadow-sm lg:p-6", className)}>
      <h2 className="border-b border-line pb-4 text-xl font-semibold">{title}</h2>
      <InfoList
        className="py-5"
        items={[
          { icon: Stethoscope, label: "Bác sĩ", value: doctor?.display_name ?? pending },
          { icon: Building2, label: "Chuyên khoa", value: doctor?.department.name ?? pending },
          { icon: Clock, label: "Thời gian", value: startsAt ? `${formatTime(startsAt)} · ${formatDateLong(startsAt)}` : pending },
          { icon: MapPin, label: "Địa điểm", value: doctor?.room },
          { icon: User, label: "Người khám", value: patientName },
          { icon: FileText, label: "Lý do khám", value: reason },
          { icon: Shield, label: "Hình thức", value: useBhyt === undefined ? null : useBhyt ? "Khám BHYT" : "Khám dịch vụ" },
          { icon: Wallet, label: "Phí khám", value: doctor ? `${formatMoney(fee ?? doctor.fee)}, thanh toán tại quầy` : null },
        ]}
      />
      {children && <div className="flex flex-col gap-4">{children}</div>}
    </section>
  );
}

/** Khối chi tiết của trang lịch hẹn và trang đặt thành công. */
export function AppointmentDetails({ appointment, actions }: { appointment: Appointment; actions?: ReactNode }) {
  const { doctor } = appointment;
  const facts = [
    { icon: Calendar, label: "Ngày", value: formatDateLong(appointment.starts_at) },
    { icon: Clock, label: "Giờ", value: formatTimeRange(appointment.starts_at, appointment.ends_at) },
    { icon: MapPin, label: "Phòng", value: doctor.room },
  ];
  return (
    <section aria-label="Chi tiết lịch hẹn" className="rounded-md border border-line bg-surface p-5 shadow-xs lg:p-6">
      <div className="flex items-center gap-4">
        <DoctorAvatar doctor={doctor} size="md" className="size-14" />
        <div className="min-w-0">
          <p className="text-lg font-semibold">{doctor.display_name}</p>
          <p className="text-sm text-ink-muted">Khoa {doctor.department.name}</p>
        </div>
      </div>
      <dl className="my-5 grid gap-4 rounded-md bg-primary-50 p-4 sm:grid-cols-3 sm:p-5">
        {facts.map(({ icon: Icon, label, value }) => (
          <div key={label}>
            <dt className="flex items-center gap-1.5 text-13 text-primary-700">
              <Icon aria-hidden className="size-4" />
              {label}
            </dt>
            <dd className="mt-1 font-medium">{value}</dd>
          </div>
        ))}
      </dl>
      <InfoList
        items={[
          { icon: User, label: "Người khám", value: patientLabel(appointment.patient) },
          { icon: FileText, label: "Lý do khám", value: appointment.reason },
          { icon: Shield, label: "Hình thức", value: appointment.use_bhyt ? "Khám BHYT" : "Khám dịch vụ" },
          { icon: Wallet, label: "Phí khám", value: `${formatMoney(appointment.fee)}, thanh toán tại quầy` },
          { icon: MessageCircle, label: "Kênh đặt", value: `${channelLabels[appointment.channel]} · ${formatDateTime(appointment.created_at)}` },
          { icon: RefreshCw, label: "Số lần đã đổi", value: `${appointment.reschedule_count}/${appointment.max_reschedules}` },
          { label: "Lý do hủy", value: appointment.cancel_reason },
        ]}
      />
      {actions && <div className="mt-6 flex flex-wrap gap-2.5">{actions}</div>}
    </section>
  );
}

/** Mã QR đưa cho lễ tân. Nền trắng cả ở bản tối để máy quét đọc được. */
export function AppointmentQr({ qrToken, code, className }: { qrToken: string; code: string; className?: string }) {
  return (
    <div className={cn("flex flex-col items-center gap-4", className)}>
      <div className="rounded-16 bg-on-dark p-4 text-primary-900 shadow-sm ring-1 ring-line">
        <QRCodeSVG value={`ANTAM:${qrToken}`} size={148} level="M" bgColor="transparent" fgColor="currentColor" title={`Mã QR check-in của lịch ${code}`} />
      </div>
      <p data-testid="appointment-code" className="text-lg font-medium tracking-wide text-primary-700">
        {code}
      </p>
    </div>
  );
}

const timelineLabels: Record<TimelineItem["key"], string> = {
  created: "Đã đặt lịch",
  email_sent: "Đã gửi email xác nhận",
  remind_24h: "Nhắc lịch trước 24 giờ",
  remind_2h: "Nhắc lịch trước 2 giờ",
  check_in: "Check-in tại quầy",
  completed: "Hoàn thành khám",
  cancelled: "Đã hủy lịch",
  no_show: "Vắng mặt",
};

const timelineStates: Record<TimelineItem["state"], { dot: string; text: string; note: string }> = {
  done: { dot: "bg-success text-on-primary", text: "text-ink", note: "" },
  current: { dot: "border-2 border-primary-600 bg-surface", text: "text-ink", note: "" },
  upcoming: { dot: "bg-muted", text: "text-ink-muted", note: "Dự kiến " },
  skipped: { dot: "bg-muted", text: "text-ink-muted line-through", note: "" },
};

export function AppointmentTimeline({ items }: { items: readonly TimelineItem[] }) {
  return (
    <ol className="flex flex-col">
      {items.map(({ key, state, at }, index) => {
        const { dot, text, note } = timelineStates[state];
        const isBad = state === "done" && (key === "cancelled" || key === "no_show");
        return (
          <li key={key} aria-current={state === "current" ? "step" : undefined} className="relative flex gap-3 pb-5 last:pb-0">
            {index < items.length - 1 && <span aria-hidden className="absolute top-6 bottom-0 left-2.5 w-px -translate-x-1/2 bg-line" />}
            <span aria-hidden className={cn("mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full", dot, isBad && "bg-danger")}>
              {state === "done" && <Check className="size-3.5" strokeWidth={3} />}
            </span>
            <span className="min-w-0">
              <span className={cn("block text-sm font-medium", text)}>{timelineLabels[key]}</span>
              {state === "skipped" ? (
                <span className="block text-13 text-ink-muted">Không áp dụng</span>
              ) : (
                at && <span className="block text-13 text-ink-muted">{`${state === "current" ? "Dự kiến " : note}${formatDateTime(at)}`}</span>
              )}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
