"use client";

import { QRCodeSVG } from "qrcode.react";
import { formatMoney } from "@/lib/format";
import type { PaymentView, ServiceLine } from "@/lib/api/types";

/** Các dòng của phiếu thu và tổng tiền. */
export function ReceiptLines({ lines, amount }: { lines: readonly ServiceLine[]; amount: number }) {
  return (
    <div className="text-sm">
      <ul className="divide-y divide-line">
        {lines.map((line) => (
          <li key={line.service_code ?? "fee"} className="flex items-start justify-between gap-4 py-2">
            <span className="min-w-0 wrap-break-word">
              {line.name}
              {line.quantity > 1 && <span className="text-ink-muted"> × {line.quantity}</span>}
            </span>
            <span className="shrink-0 tabular-nums">{formatMoney(line.price * line.quantity)}</span>
          </li>
        ))}
      </ul>
      <p className="mt-1 flex items-baseline justify-between gap-4 border-t border-line-strong pt-3 font-semibold">
        <span>Tổng phải trả</span>
        <span className="text-lg tabular-nums">{formatMoney(amount)}</span>
      </p>
    </div>
  );
}

type Qr = NonNullable<NonNullable<PaymentView["payment"]>["qr"]>;

/** Mã VietQR vẽ ngay trong trang, không gửi chuỗi sang dịch vụ tạo ảnh nào. */
export function TransferQr({ qr, total }: { qr: Qr; total: number }) {
  return (
    <div className="flex flex-col items-center gap-3 text-center text-sm">
      <div className="rounded-16 bg-on-dark p-4 text-primary-900 shadow-sm ring-1 ring-line">
        <QRCodeSVG value={qr.qr_code} size={200} level="M" bgColor="transparent" fgColor="currentColor" title="Mã QR chuyển khoản" />
      </div>
      <p className="text-lg font-semibold tabular-nums">{formatMoney(qr.amount)}</p>
      {qr.amount !== total && <p className="font-medium text-warning">Chế độ thử: mã này chỉ thu {formatMoney(qr.amount)}.</p>}
      <p className="text-ink-muted wrap-break-word">
        {qr.account_name} · {qr.account_number}
        <br />
        Nội dung: <span className="font-medium text-ink">{qr.description}</span>
      </p>
      <p className="text-13 text-ink-muted">Mã còn hiệu lực khoảng {Math.max(1, Math.ceil(qr.seconds_left / 60))} phút. Trang tự cập nhật khi nhận được tiền.</p>
    </div>
  );
}
