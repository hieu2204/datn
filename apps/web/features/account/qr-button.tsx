"use client";

import { QrCode } from "lucide-react";
import type { Appointment } from "@/lib/api/types";
import { formatDateLong, formatTime } from "@/lib/format";
import { AppointmentQr } from "@/components/domain/appointment";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";

/** Mở mã QR ngay tại danh sách, để đứng ở quầy không phải tìm trong trang chi tiết. */
export function QrButton({ appointment }: { appointment: Appointment }) {
  const { code, doctor, qr_token: qrToken, starts_at: startsAt } = appointment;
  if (!qrToken) return null;
  return (
    <Dialog
      title="Mã QR check-in"
      description={`${doctor.display_name}, ${formatTime(startsAt)} ${formatDateLong(startsAt)}`}
      data-testid="qr-dialog"
      trigger={
        <Button variant="soft" data-testid={`qr-${code}`} className="max-sm:px-2">
          <QrCode aria-hidden />
          Mã QR
        </Button>
      }
    >
      <AppointmentQr qrToken={qrToken} code={code} />
      <p className="mt-4 text-center text-sm">Đưa mã này cho quầy tiếp đón khi đến bệnh viện.</p>
    </Dialog>
  );
}
