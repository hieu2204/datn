"use client";

import { useQuery } from "@tanstack/react-query";
import { Check, Clock, Mail, MapPin, QrCode, Shield, Stethoscope, User, Wallet } from "lucide-react";
import Link from "next/link";
import { QRCodeSVG } from "qrcode.react";
import { api } from "@/lib/api/client";
import { formatDateLong, formatMoney, formatTime } from "@/lib/format";
import { patientLabel } from "@/components/domain/appointment";
import { DoctorAvatar } from "@/components/domain/doctor-card";
import { StatusBadge } from "@/components/domain/status-badge";
import { Button } from "@/components/ui/button";
import { InfoList } from "@/components/ui/info-list";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/states";
import { PatientGate } from "./patient-gate";
import { useMe } from "@/lib/session";

export const appointmentKey = (code: string) => ["appointments", "detail", code] as const;

export function useAppointment(code: string) {
  const { me } = useMe();
  return useQuery({
    queryKey: appointmentKey(code),
    queryFn: ({ signal }) => api.get("/appointments/{code}", { params: { code }, signal }),
    enabled: me?.role === "patient",
  });
}

function Success({ code }: { code: string }) {
  const { me } = useMe();
  const { data: appointment, isPending, error, refetch, isFetching } = useAppointment(code);

  if (isPending) {
    return (
      <LoadingRegion label="Đang tải lịch hẹn" className="mx-auto flex max-w-160 flex-col items-center gap-6 px-4 py-12">
        <Skeleton className="size-18 rounded-full" />
        <Skeleton className="h-10 w-72" />
        <Skeleton className="h-96 w-full rounded-lg" />
      </LoadingRegion>
    );
  }
  if (!appointment) {
    return (
      <ErrorState
        error={error}
        onRetry={() => void refetch()}
        retrying={isFetching}
        className="py-24"
        action={
          <Button variant="secondary" asChild>
            <Link href="/tai-khoan/lich-hen">Xem lịch của tôi</Link>
          </Button>
        }
      />
    );
  }

  const { doctor, status } = appointment;
  const confirmed = status === "confirmed";
  return (
    <div className="relative isolate overflow-hidden">
      <div aria-hidden className="absolute inset-x-0 top-0 -z-10 h-96 bg-hero [mask-image:linear-gradient(black,transparent)]" />
      <div className="mx-auto max-w-168 px-4 pt-10 pb-16 lg:pt-14">
        <div className="flex flex-col items-center text-center">
          {confirmed ? (
            <span aria-hidden className="relative flex size-18 items-center justify-center rounded-full bg-success-bg text-success">
              <span className="absolute inset-0 animate-ping rounded-full bg-success-bg [animation-iteration-count:2]" />
              <Check className="relative size-9 animate-pop-in" strokeWidth={2.25} />
            </span>
          ) : (
            <StatusBadge status={status} />
          )}
          <h1 className="mt-5 text-3xl font-bold">{confirmed ? "Đặt lịch thành công" : `Lịch hẹn ${appointment.code}`}</h1>
          {confirmed && me && (
            <p className="mt-2 flex items-start gap-2 text-ink-muted">
              <Mail aria-hidden className="mt-1 size-4 shrink-0" />
              <span className="wrap-anywhere">Email xác nhận được gửi tới {me.email}</span>
            </p>
          )}
        </div>

        <section aria-label="Phiếu hẹn" className="relative mt-7 animate-pop-in rounded-lg border border-line bg-surface p-5 shadow-md sm:p-8">
          <span aria-hidden className="absolute -top-px left-8 h-0.5 w-16 rounded-full bg-primary-600" />
          <div className="flex items-center justify-between gap-3 border-b border-line pb-5 sm:gap-4">
            <div className="min-w-0">
              <p className="flex items-center gap-1.5 text-13 text-ink-muted">
                <QrCode aria-hidden className="size-4" />
                Mã lịch hẹn
              </p>
              <p data-testid="appointment-code" className="mt-1 text-base font-bold whitespace-nowrap text-primary-700 tabular-nums sm:text-2xl sm:tracking-wide">
                {appointment.code}
              </p>
            </div>
            {appointment.qr_token && (
              // Nền trắng cả ở bản tối để máy quét đọc được.
              <div className="shrink-0 rounded-md bg-on-dark p-2.5 text-primary-900 shadow-sm ring-1 ring-line">
                <QRCodeSVG value={`ANTAM:${appointment.qr_token}`} size={88} level="M" bgColor="transparent" fgColor="currentColor" title={`Mã QR check-in của lịch ${appointment.code}`} />
              </div>
            )}
          </div>
          <div className="flex items-center gap-4 py-5">
            <DoctorAvatar doctor={doctor} size="md" className="size-14" />
            <div className="min-w-0">
              <p className="text-2xl font-bold tabular-nums">{formatTime(appointment.starts_at)}</p>
              <p className="text-sm text-ink-muted">{formatDateLong(appointment.starts_at)}</p>
            </div>
          </div>
          <InfoList
            items={[
              { icon: Stethoscope, label: "Bác sĩ", value: `${doctor.display_name} · ${doctor.department.name}` },
              { icon: Clock, label: "Thời gian", value: `${formatTime(appointment.starts_at)} · ${formatDateLong(appointment.starts_at)}` },
              { icon: MapPin, label: "Địa điểm", value: doctor.room },
              { icon: User, label: "Người khám", value: patientLabel(appointment.patient) },
              { icon: Shield, label: "Hình thức", value: appointment.use_bhyt ? "Khám BHYT" : "Khám dịch vụ" },
              { icon: Wallet, label: "Phí khám", value: `${formatMoney(appointment.fee)}, thanh toán tại quầy` },
            ]}
          />
          {confirmed && (
            <div className="mt-5 rounded-md bg-primary-50 p-4 text-sm">
              <p className="font-semibold text-primary-700">Khi đến bệnh viện</p>
              <p className="mt-1">Đến quầy tiếp đón tầng 1 trước giờ khám 15 phút. Xuất trình mã QR hoặc mã lịch hẹn, căn cước và thẻ BHYT nếu có.</p>
            </div>
          )}
        </section>

        <div className="mt-6 flex flex-col-reverse justify-center gap-2.5 sm:flex-row">
          <Button variant="ghost" size="lg" asChild>
            <Link href="/">Về trang chủ</Link>
          </Button>
          <Button variant="secondary" size="lg" asChild>
            <Link href={`/tai-khoan/lich-hen/${appointment.code}`}>Xem phiếu hẹn</Link>
          </Button>
          <Button size="lg" asChild>
            <Link href="/tai-khoan/lich-hen">Xem lịch của tôi</Link>
          </Button>
        </div>
      </div>
    </div>
  );
}

export function BookingSuccess({ code }: { code: string }) {
  return (
    <PatientGate title="Đăng nhập để xem lịch hẹn">
      <Success code={code} />
    </PatientGate>
  );
}
