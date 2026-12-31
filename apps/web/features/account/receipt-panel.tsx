"use client";

import { useQuery } from "@tanstack/react-query";
import { Printer } from "lucide-react";
import { ReceiptLines, TransferQr } from "@/components/domain/receipt";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/states";
import { api } from "@/lib/api/client";
import { formatDateTime } from "@/lib/format";
import { printArea } from "@/lib/print";

/** Phiếu thu của buổi khám; chưa được lập thì không hiện gì. */
export function ReceiptPanel({ code }: { code: string }) {
  const { data, error, isLoadingError, refetch } = useQuery({
    queryKey: ["receipt", code],
    queryFn: ({ signal }) => api.get("/appointments/{code}/payment", { params: { code }, signal }),
    // Đang chờ chuyển khoản thì hỏi dày; chưa lập phiếu thì thỉnh thoảng hỏi lại là đủ.
    refetchInterval: (query) => {
      const status = query.state.data?.payment?.status;
      return status === "paid" ? false : status === "pending" ? 5_000 : 30_000;
    },
  });
  if (isLoadingError) return <ErrorState error={error} onRetry={() => void refetch()} />;
  const payment = data?.payment;
  if (!data || !payment || (payment.status !== "pending" && payment.status !== "paid")) return null;
  return (
    <section className="print-area rounded-lg border border-line bg-surface p-5 shadow-xs lg:p-6" data-testid="payment-status">
      <p className="hidden text-sm font-semibold print:block">Bệnh viện An Tâm</p>
      <h2 className="text-lg font-semibold">Phiếu thu · {data.patient_name}</h2>
      <p className="mb-3 text-13 text-ink-muted tabular-nums">{data.code}</p>
      <ReceiptLines lines={data.lines} amount={data.amount} />
      {payment.status === "paid" ? (
        <>
          <Alert tone="success" className="mt-4">
            Đã thanh toán{payment.paid_at && ` lúc ${formatDateTime(payment.paid_at)}`}.
          </Alert>
          <Button variant="secondary" className="mt-3" onClick={(event) => printArea(event.currentTarget)}>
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
