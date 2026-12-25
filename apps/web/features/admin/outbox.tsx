"use client";

import { MailOpen, ShieldCheck } from "lucide-react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Badge, type BadgeTone } from "@/components/ui/badge";
import { Pagination } from "@/components/ui/pagination";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { DataTable } from "@/components/ui/table";
import { api } from "@/lib/api/client";
import type { Schema } from "@/lib/api/types";
import { formatDateTime } from "@/lib/format";
import { mailKindLabels } from "@/lib/labels";
import { ADMIN_KEY } from "./shared";

const statuses: Record<Schema<"OutboxItem">["status"], { label: string; tone: BadgeTone }> = {
  pending: { label: "Chờ gửi", tone: "warning" },
  sent: { label: "Đã gửi", tone: "success" },
  failed: { label: "Lỗi", tone: "danger" },
};

function MailStatus({ item }: { item: Schema<"OutboxItem"> }) {
  return (
    <span className="flex shrink-0 flex-col items-start gap-0.5">
      <Badge tone={statuses[item.status].tone}>{statuses[item.status].label}</Badge>
      {item.status !== "sent" && item.attempts > 0 && <span className="pl-1 text-xs text-ink-muted">Đã thử {item.attempts} lần</span>}
    </span>
  );
}

/** Nhật ký thư: máy chủ không trả nội dung nên ở đây chỉ có tiêu đề và trạng thái. */
export function Outbox() {
  const [page, setPage] = useState(1);
  const query = useQuery({
    queryKey: [...ADMIN_KEY, "outbox", page],
    queryFn: ({ signal }) => api.get("/admin/outbox", { query: { page, page_size: 10 }, signal }),
    placeholderData: keepPreviousData,
  });
  return (
    <section aria-labelledby="nhat-ky-thu" className="mt-8">
      <h2 id="nhat-ky-thu" className="text-lg font-semibold">
        Nhật ký thư
      </h2>
      <p className="mt-0.5 mb-4 flex items-center gap-1.5 text-13 text-ink-muted">
        <ShieldCheck aria-hidden className="size-4" />
        Nội dung thư không hiện ở đây vì có thông tin khám bệnh.
      </p>
      {query.isLoadingError ? (
        <ErrorState error={query.error} onRetry={() => void query.refetch()} retrying={query.isFetching} className="rounded-16 border border-line bg-surface" />
      ) : (
        <>
          <DataTable
            caption="Nhật ký thư"
            loading={query.isPending}
            rows={query.data?.items ?? []}
            rowKey={(row) => row.id}
            columns={[
              { key: "at", header: "Lúc", nowrap: true, cell: (row) => <span className="tabular-nums">{formatDateTime(row.created_at)}</span> },
              { key: "kind", header: "Loại thư", nowrap: true, strong: true, cell: (row) => mailKindLabels[row.kind] },
              { key: "to", header: "Người nhận", cell: (row) => row.to_email },
              { key: "subject", header: "Tiêu đề", className: "min-w-52", cell: (row) => row.subject },
              {
                key: "status",
                header: "Trạng thái",
                cell: (row) => <MailStatus item={row} />,
              },
            ]}
            renderCard={(row) => (
              <div className="rounded-16 border border-line bg-surface p-4 text-sm shadow-xs">
                <div className="flex items-start justify-between gap-3">
                  <span className="font-medium">{mailKindLabels[row.kind]}</span>
                  <MailStatus item={row} />
                </div>
                <p className="mt-1">{row.subject}</p>
                <p className="mt-1 text-13 break-words text-ink-muted tabular-nums">
                  {row.to_email} · {formatDateTime(row.created_at)}
                </p>
              </div>
            )}
            empty={<EmptyState icon={MailOpen} title="Chưa có thư nào" className="py-9" />}
          />
          {query.data && <Pagination className="mt-4" page={query.data.page} pageSize={query.data.page_size} total={query.data.total} onPageChange={setPage} unit="thư" />}
        </>
      )}
    </section>
  );
}
