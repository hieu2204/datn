"use client";

import { useQuery } from "@tanstack/react-query";
import { Printer } from "lucide-react";
import { ReceiptLines, TransferQr } from "@/components/domain/receipt";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import { formatDateTime } from "@/lib/format";

/** Phiếu thu của buổi khám; chưa được lập thì không hiện gì. */
export function ReceiptPanel({ code }: { code: string }) {
  const { data } = useQuery({
    queryKey: ["receipt", code],
    queryFn: ({ signal }) => api.get("/appointments/{code}/payment", { params: { code }, signal }),
    refetchInterval: (query) => (query.state.data?.payment?.status === "paid" ? false : 5_000),
  });
  const payment = data?.payment;
  if (!data || !payment || (payment.status !== "pending" && payment.status !== "paid")) return null;
  return (
    <section className="print-area rounded-lg border border-line bg-surface p-5 shadow-xs lg:p-6" data-testid="payment-status">
      <h2 className="mb-3 text-lg font-semibold">Phiếu thu</h2>
      <ReceiptLines lines={data.lines} amount={data.amount} />
      {payment.status === "paid" ? (
        <>
          <Alert tone="success" className="mt-4">
            Đã thanh toán{payment.paid_at && ` lúc ${formatDateTime(payment.paid_at)}`}.
          </Alert>
          <Button variant="secondary" className="mt-3" onClick={() => window.print()}>
            <Printer aria-hidden />
            In phiếu
          </Button>
        </>
      ) : (
        <div className="mt-5">{payment.qr && <TransferQr qr={payment.qr} total={payment.amount} />}</div>
      )}
    </section>
  );
}
