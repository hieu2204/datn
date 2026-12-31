"use client";

import { Check, Link2, X } from "lucide-react";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Textarea } from "@/components/ui/input";
import { Pagination } from "@/components/ui/pagination";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { Tabs } from "@/components/ui/tabs";
import { toast } from "@/components/ui/toast";
import { api, type ApiResponse } from "@/lib/api/client";
import { formatDate, formatDateTime } from "@/lib/format";
import { genderLabels } from "@/lib/labels";
import { ADMIN_KEY } from "./shared";

type LinkRequest = ApiResponse<"get", "/admin/link-requests">["items"][number];
type Status = LinkRequest["status"];

const tabs: { value: Status; label: string }[] = [
  { value: "pending", label: "Chờ duyệt" },
  { value: "approved", label: "Đã duyệt" },
  { value: "rejected", label: "Đã từ chối" },
];
const LINKS_KEY = [...ADMIN_KEY, "link-requests"];

/** Lễ tân gửi yêu cầu nối hồ sơ lập tại quầy vào tài khoản; chỉ khi duyệt người bệnh mới thấy lịch. */
export function LinkRequests() {
  const [status, setStatus] = useState<Status>("pending");
  const [page, setPage] = useState(1);
  const query = useQuery({
    queryKey: [...LINKS_KEY, status, page],
    queryFn: ({ signal }) => api.get("/admin/link-requests", { query: { status, page }, signal }),
    placeholderData: keepPreviousData,
  });

  return (
    <>
      <PageHeader title="Duyệt nối hồ sơ" icon={Link2} tone="teal" description="Chủ tài khoản được duyệt sẽ thấy lịch khám, kết quả và phiếu thu của hồ sơ" />
      <Tabs<Status>
        aria-label="Trạng thái yêu cầu"
        className="mt-4"
        value={status}
        onValueChange={(next) => {
          setStatus(next);
          setPage(1);
        }}
        items={tabs}
      >
        {query.isPending ? (
          <LoadingRegion className="flex flex-col gap-4">
            <Skeleton className="h-40 rounded-lg" />
          </LoadingRegion>
        ) : query.isLoadingError || !query.data ? (
          <ErrorState error={query.error} onRetry={() => void query.refetch()} retrying={query.isFetching} className="rounded-16 border border-line bg-surface" />
        ) : query.data.items.length === 0 ? (
          <EmptyState icon={Link2} title="Không có yêu cầu nào" description="Yêu cầu lễ tân gửi từ trang tra cứu bệnh nhân sẽ hiện ở đây." className="rounded-16 border border-line bg-surface" />
        ) : (
          <>
            <ul className="flex flex-col gap-4" data-testid="link-requests">
              {query.data.items.map((item) => (
                <li key={item.id}>
                  <RequestCard item={item} />
                </li>
              ))}
            </ul>
            <Pagination className="mt-5" page={query.data.page} pageSize={query.data.page_size} total={query.data.total} onPageChange={setPage} unit="yêu cầu" />
          </>
        )}
      </Tabs>
    </>
  );
}

function RequestCard({ item }: { item: LinkRequest }) {
  const { patient, account } = item;
  return (
    <article className="rounded-lg border border-line bg-surface p-5 shadow-xs">
      <div className="grid grid-cols-1 gap-4 text-sm sm:grid-cols-2">
        <div className="min-w-0 wrap-break-word">
          <h2 className="text-13 text-ink-muted">Hồ sơ lập tại quầy</h2>
          <p className="font-semibold">{patient.full_name}</p>
          <p>
            {genderLabels[patient.gender]} · sinh {formatDate(patient.dob)}
          </p>
          <p>
            {patient.phone_masked ?? "Chưa có số điện thoại"} · BHYT {patient.bhyt_masked ?? "chưa có"}
          </p>
          <p>{patient.appointment_count} lịch hẹn</p>
        </div>
        <div className="min-w-0 wrap-break-word">
          <h2 className="text-13 text-ink-muted">Tài khoản nhận hồ sơ</h2>
          <p className="font-semibold">{account.full_name}</p>
          <p>{account.email}</p>
          <p>{account.phone_masked ?? "Chưa có số điện thoại"}</p>
        </div>
      </div>
      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
        <p className="min-w-0 text-13 wrap-break-word text-ink-muted">
          {item.requested_by_name ?? "Nhân viên"} gửi lúc {formatDateTime(item.requested_at)}
          {item.decided_at && ` · xử lý lúc ${formatDateTime(item.decided_at)}`}
          {item.reject_reason && ` · lý do từ chối: ${item.reject_reason}`}
        </p>
        {item.status === "pending" && (
          <div className="flex gap-2.5">
            <Reject item={item} />
            <Approve item={item} />
          </div>
        )}
      </div>
    </article>
  );
}

/** Lỗi cũng làm mới: thường là do yêu cầu đã được người khác xử lý. */
function useRefresh() {
  const client = useQueryClient();
  return () => void client.invalidateQueries({ queryKey: LINKS_KEY });
}

const account = (item: LinkRequest) => `${item.account.full_name} (${item.account.email})`;

function Approve({ item }: { item: LinkRequest }) {
  const refresh = useRefresh();
  return (
    <ConfirmDialog
      trigger={
        <Button data-testid="link-approve">
          <Check aria-hidden />
          Duyệt
        </Button>
      }
      title="Duyệt nối hồ sơ?"
      description={`Tài khoản ${account(item)} sẽ thấy mọi lịch khám và kết quả của ${item.patient.full_name}, và nhận thông báo.`}
      confirmLabel="Duyệt"
      onConfirm={async () => {
        try {
          await api.post("/admin/link-requests/{request_id}/approve", { params: { request_id: item.id } });
        } finally {
          refresh();
        }
        toast.success("Đã nối hồ sơ vào tài khoản");
      }}
    />
  );
}

function Reject({ item }: { item: LinkRequest }) {
  const refresh = useRefresh();
  const [reason, setReason] = useState("");
  return (
    <ConfirmDialog
      trigger={
        <Button variant="secondary" data-testid="link-reject">
          <X aria-hidden />
          Từ chối
        </Button>
      }
      title="Từ chối yêu cầu?"
      description={`Hồ sơ ${item.patient.full_name} không được nối vào ${account(item)}.`}
      confirmLabel="Từ chối"
      tone="danger"
      confirmDisabled={reason.trim().length < 3}
      onConfirm={async () => {
        try {
          await api.post("/admin/link-requests/{request_id}/reject", { params: { request_id: item.id }, body: { reason: reason.trim() } });
        } finally {
          refresh();
        }
        toast.success("Đã từ chối yêu cầu");
      }}
    >
      <Field label="Lý do từ chối" required>
        <Textarea rows={3} maxLength={300} value={reason} onChange={(event) => setReason(event.target.value)} />
      </Field>
    </ConfirmDialog>
  );
}
