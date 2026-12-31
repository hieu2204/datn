"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Banknote, QrCode, ReceiptText, Undo2, X } from "lucide-react";
import { useState } from "react";
import { ReceiptLines, TransferQr } from "@/components/domain/receipt";
import { PageHeader } from "@/components/layout/page-header";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { api } from "@/lib/api/client";
import { isApiError } from "@/lib/api/error";
import type { PaymentView } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { errorMessage, fieldErrors } from "@/lib/errors";
import { formatDateTime, formatMoney, formatTime } from "@/lib/format";
import { STAFF_KEY, useBilling, useReceipt } from "./queries";

const statusText = { paid: "Đã thu", pending: "Chờ chuyển khoản", cancelled: "Chưa thu", expired: "Chưa thu" } as const;

/** Lịch đã khám trong ngày: bên trái là danh sách, bên phải là phiếu thu đang mở. */
export function Billing() {
  const [unpaid, setUnpaid] = useState(false);
  const billing = useBilling(unpaid);
  const [code, setCode] = useState<string | null>(null);
  const items = billing.data?.items ?? [];
  // Ghim phiếu đang mở: thu xong, lịch đổi chỗ hay rời danh sách thì phiếu vẫn ở đó để xem và in.
  if (code === null && items[0]) setCode(items[0].appointment.code);

  return (
    <>
      <PageHeader
        title="Thu phí"
        icon={ReceiptText}
        tone="teal"
        description={unpaid ? "Mọi lịch đã khám trong 60 ngày chưa thu" : "Lịch đã khám hôm nay, chưa thu xếp trước"}
        actions={
          <Button variant="secondary" aria-pressed={unpaid} data-testid="billing-unpaid" onClick={() => {
            setUnpaid(!unpaid);
            setCode(null);
          }}>
            {unpaid ? "Xem hôm nay" : "Xem lịch còn chưa thu"}
          </Button>
        }
      />
      {billing.isLoadingError ? (
        <ErrorState error={billing.error} onRetry={() => void billing.refetch()} retrying={billing.isFetching} className="mt-6 rounded-16 border border-line bg-surface" />
      ) : billing.isPending ? (
        <Skeleton className="mt-6 h-80 rounded-16" />
      ) : !code ? (
        <EmptyState
          icon={ReceiptText}
          title={unpaid ? "Không còn lịch nào chưa thu" : "Chưa có lịch nào khám xong"}
          description={unpaid ? "Mọi lịch đã khám đều đã thu." : "Bác sĩ hoàn thành ca khám thì lịch tự hiện ở đây."}
        />
      ) : (
        <div className="mt-6 grid grid-cols-1 items-start gap-5 xl:grid-cols-[minmax(0,1fr)_24rem]">
          <ul className="flex flex-col gap-2.5">
            {items.map(({ appointment, amount }) => {
              const status = appointment.payment_status;
              return (
                <li key={appointment.code}>
                  <button
                    type="button"
                    aria-pressed={appointment.code === code}
                    onClick={() => setCode(appointment.code)}
                    className={cn(
                      "flex w-full flex-wrap items-center justify-between gap-3 rounded-16 border bg-surface p-4 text-left shadow-xs",
                      appointment.code === code ? "border-primary-600" : "border-line",
                    )}
                  >
                    <span className="min-w-0">
                      <span className="block font-medium">{appointment.patient.full_name}</span>
                      <span className="block text-13 text-ink-muted">
                        {unpaid ? formatDateTime(appointment.starts_at) : formatTime(appointment.starts_at)} · {appointment.doctor.display_name} · {appointment.code}
                      </span>
                    </span>
                    <span className="text-right">
                      <span className="block font-semibold tabular-nums">{formatMoney(amount)}</span>
                      <span className={cn("block text-13 font-medium", status === "paid" ? "text-success" : "text-warning")}>{status ? statusText[status] : "Chưa thu"}</span>
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
          <ReceiptPanel key={code} code={code} />
        </div>
      )}
    </>
  );
}

type Body = { method: "cash" | "qr"; prices: Record<string, number>; bhyt_amount: number | null; note: string | null };

function ReceiptPanel({ code }: { code: string }) {
  const client = useQueryClient();
  const receipt = useReceipt(code);
  const [prices, setPrices] = useState<Record<string, number>>({});
  const [bhyt, setBhyt] = useState("");
  const [note, setNote] = useState("");
  const [reason, setReason] = useState("");

  const done = (view: PaymentView) => {
    client.setQueryData([...STAFF_KEY, "receipt", code], view);
    void client.invalidateQueries({ queryKey: STAFF_KEY });
  };
  const create = useMutation({
    mutationFn: (body: Body) => api.post("/staff/appointments/{code}/payment", { params: { code }, body }),
    onSuccess: done,
  });
  const cancel = useMutation({
    mutationFn: () => api.post("/staff/appointments/{code}/payment/cancel", { params: { code } }),
    onSuccess: done,
  });

  if (receipt.isLoadingError) return <ErrorState error={receipt.error} onRetry={() => void receipt.refetch()} />;
  if (!receipt.data) return <Skeleton className="h-80 rounded-16" />;

  const view = receipt.data;
  const { payment } = view;
  const open = !payment || payment.status === "cancelled" || payment.status === "expired";
  const lines = open ? view.lines.map((line) => ({ ...line, price: (line.service_code && prices[line.service_code]) || line.price })) : view.lines;
  const amount = !open ? view.amount : view.use_bhyt ? Number(bhyt || 0) : lines.reduce((sum, line) => sum + line.price * line.quantity, 0);
  const gross = lines.reduce((sum, line) => sum + line.price * line.quantity, 0);
  const over = open && view.use_bhyt && Number(bhyt || 0) > gross;
  const body = (method: Body["method"]): Body => ({ method, prices, bhyt_amount: view.use_bhyt ? Number(bhyt || 0) : null, note: note.trim() || null });
  const incomplete = view.use_bhyt && (bhyt === "" || note.trim() === "" || over);
  const error = create.error ?? cancel.error;
  // Lỗi theo trường và lỗi trả thiếu có câu riêng của máy chủ, rõ hơn câu chung theo mã.
  const errorText =
    error && (isApiError(error) && error.details.amount_received ? error.message : Object.values(fieldErrors(error)).join(" ") || errorMessage(error));

  return (
    <Card radius="lg" role="region" aria-label="Phiếu thu" className="xl:sticky xl:top-8">
      <h2 className="text-lg font-semibold">Phiếu thu · {view.patient_name}</h2>
      <p className="mb-3 text-13 text-ink-muted tabular-nums">{view.code}</p>
      <ReceiptLines lines={lines} amount={amount} />

      {open &&
        view.lines
          .filter((line) => line.price_from)
          .map((line) => (
            <Field key={line.service_code} label={`Giá ${line.name}`} hint={`Từ ${formatMoney(line.price)}`} className="mt-3">
              <Input
                type="number"
                min={line.price}
                step={1000}
                value={prices[line.service_code ?? ""] ?? ""}
                placeholder={String(line.price)}
                onChange={(event) => {
                  const rest = Object.fromEntries(Object.entries(prices).filter(([name]) => name !== line.service_code));
                  setPrices(event.target.value ? { ...rest, [line.service_code ?? ""]: Number(event.target.value) } : rest);
                }}
              />
            </Field>
          ))}
      {open && view.use_bhyt && (
        <>
          <Field
            label="Người bệnh tự trả sau BHYT"
            required
            error={over ? `Không được lớn hơn tổng phiếu ${formatMoney(gross)}.` : null}
            className="mt-3"
          >
            <Input type="number" min={0} step={1000} value={bhyt} onChange={(event) => setBhyt(event.target.value)} />
          </Field>
          <Field label="Ghi chú BHYT" required className="mt-3">
            <Input maxLength={300} value={note} onChange={(event) => setNote(event.target.value)} />
          </Field>
        </>
      )}

      <div data-testid="payment-status" className="mt-4">
        {payment?.status === "paid" && (
          <Alert tone="success" title="Đã thu">
            {payment.method === "cash" ? "Tiền mặt" : "Chuyển khoản QR"}
            {payment.paid_at && ` lúc ${formatDateTime(payment.paid_at)}`}
          </Alert>
        )}
        {payment?.status === "expired" && <Alert tone="warning">Mã QR trước đã hết hạn.</Alert>}
      </div>
      {view.amount_received > 0 && (
        <div data-testid="payment-received" className="mt-4">
          <Alert tone="warning" title={`Đã nhận ${formatMoney(view.amount_received)} qua mã QR, chưa khớp phiếu`}>
            Khách chuyển thiếu, hoặc tiền về sau khi mã đã hủy hay hết hạn. Hãy đối soát trên payOS hoặc sao kê trước khi thu thêm.
          </Alert>
        </div>
      )}
      {payment?.status === "pending" && payment.qr && <TransferQr qr={payment.qr} total={payment.amount} />}
      {errorText && (
        <Alert tone="danger" className="mt-4">
          {errorText}
        </Alert>
      )}

      {open && (
        <div className="mt-5 flex flex-col gap-2.5">
          {view.qr_enabled && (
            <Button fullWidth size="lg" data-testid="payment-qr" loading={create.isPending} disabled={incomplete || amount <= 0} onClick={() => create.mutate(body("qr"))}>
              <QrCode aria-hidden />
              Tạo mã QR
            </Button>
          )}
          <ConfirmDialog
            trigger={
              <Button fullWidth variant="secondary" data-testid="payment-cash" disabled={incomplete || create.isPending}>
                <Banknote aria-hidden />
                Thu tiền mặt
              </Button>
            }
            title="Đã nhận đủ tiền mặt?"
            description={`${view.patient_name} · ${formatMoney(amount)}. Phiếu đã thu không sửa được.`}
            confirmLabel="Đã nhận tiền"
            onConfirm={async () => {
              await create.mutateAsync(body("cash"));
            }}
          />
        </div>
      )}
      {payment?.status === "paid" && view.can_void && (
        <div className="mt-4 flex flex-col gap-2.5">
            <ConfirmDialog
              trigger={
                <Button variant="secondary" data-testid="payment-void">
                  <Undo2 aria-hidden />
                  Hủy phiếu thu nhầm
                </Button>
              }
              title="Hủy phiếu tiền mặt đã thu?"
              description={`${view.patient_name} · ${formatMoney(view.amount)}. Việc này được ghi vào nhật ký.`}
              confirmLabel="Hủy phiếu"
              confirmDisabled={reason.trim().length < 3}
              onConfirm={async () => {
                done(await api.post("/staff/appointments/{code}/payment/void", { params: { code }, body: { reason: reason.trim() } }));
                setReason("");
              }}
            >
              <Field label="Lý do hủy" required>
                <Input maxLength={300} value={reason} onChange={(event) => setReason(event.target.value)} />
              </Field>
            </ConfirmDialog>
        </div>
      )}
      {payment?.status === "pending" && (
        <Button fullWidth variant="secondary" className="mt-4" data-testid="payment-cancel" loading={cancel.isPending} onClick={() => cancel.mutate()}>
          <X aria-hidden />
          Hủy mã QR để thu cách khác
        </Button>
      )}
    </Card>
  );
}
