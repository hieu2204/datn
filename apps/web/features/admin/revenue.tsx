"use client";

import { useQuery } from "@tanstack/react-query";
import { StatCard } from "@/components/domain/stat-card";
import { Card } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/states";
import { api } from "@/lib/api/client";
import { formatDayMonth, formatMoney, formatNumber } from "@/lib/format";
import { ADMIN_KEY } from "./shared";

/** Tiền đã thu theo ngày, để đối soát với két tiền mặt và sao kê ngân hàng. */
export function Revenue({ days }: { days: string }) {
  const revenue = useQuery({
    queryKey: [...ADMIN_KEY, "revenue", days],
    queryFn: ({ signal }) => api.get("/admin/revenue", { query: { days: Number(days) }, signal }),
  });
  if (revenue.isError) return <ErrorState error={revenue.error} onRetry={() => void revenue.refetch()} />;
  const data = revenue.data;
  if (!data) return null;
  const rows = data.by_day.filter((day) => day.cash + day.qr > 0).reverse();
  return (
    <section aria-labelledby="doanh-thu" className="mt-7" data-testid="revenue">
      <h2 id="doanh-thu" className="mb-3 text-lg font-semibold">
        Doanh thu · {days} ngày
      </h2>
      <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
        <StatCard emphasis label="Đã thu" value={<span className="max-sm:text-xl">{formatMoney(data.total)}</span>} hint={`${formatNumber(data.receipts)} phiếu`} />
        <StatCard label="Tiền mặt" value={<span className="max-sm:text-xl">{formatMoney(data.cash)}</span>} />
        <StatCard label="Chuyển khoản QR" value={<span className="max-sm:text-xl">{formatMoney(data.qr)}</span>} />
        <StatCard label="Đã khám, chưa thu" value={formatNumber(data.unpaid)} />
      </div>
      {rows.length > 0 && (
        <Card radius="lg" className="mt-4 overflow-x-auto">
          <table className="w-full text-sm tabular-nums">
            <thead className="text-left text-13 text-ink-muted">
              <tr>
                <th className="py-1.5 font-medium">Ngày thu</th>
                <th className="py-1.5 text-right font-medium">Tiền mặt</th>
                <th className="py-1.5 text-right font-medium">QR</th>
                <th className="py-1.5 text-right font-medium">Cộng</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {rows.map((day) => (
                <tr key={day.date}>
                  <td className="py-1.5">{formatDayMonth(day.date)}</td>
                  <td className="py-1.5 text-right">{formatMoney(day.cash)}</td>
                  <td className="py-1.5 text-right">{formatMoney(day.qr)}</td>
                  <td className="py-1.5 text-right font-medium">{formatMoney(day.cash + day.qr)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </section>
  );
}
