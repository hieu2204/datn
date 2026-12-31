"use client";

import { History } from "lucide-react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { PageHeader } from "@/components/layout/page-header";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { DataTable } from "@/components/ui/table";
import { api } from "@/lib/api/client";
import type { Schema } from "@/lib/api/types";
import { formatDateTime } from "@/lib/format";
import { roleLabels } from "@/lib/labels";
import { auditChanges } from "./audit-detail";
import { ADMIN_KEY } from "./shared";

type AuditItem = Schema<"AuditItem">;

/** Câu dễ hiểu cho từng thao tác; thao tác mới chưa có nhãn thì hiện mã gốc. */
const actionLabels: Partial<Record<string, string>> = {
  "auth.login": "Đăng nhập",
  "auth.change_password": "Đổi mật khẩu",
  "account.create": "Tạo tài khoản",
  "account.update": "Sửa tài khoản",
  "account.disable": "Khóa tài khoản",
  "account.enable": "Mở khóa tài khoản",
  "account.reset_password": "Cấp mật khẩu tạm",
  "account.unlock_booking": "Mở khóa đặt lịch",
  "department.create": "Thêm khoa",
  "department.update": "Sửa khoa",
  "doctor.create": "Thêm bác sĩ",
  "doctor.update": "Sửa thông tin bác sĩ",
  "doctor.photo": "Đổi ảnh bác sĩ",
  "doctor.shifts": "Đổi ca làm việc",
  "doctor.leave_create": "Thêm ngày nghỉ của bác sĩ",
  "doctor.leave_delete": "Xóa ngày nghỉ của bác sĩ",
  "holiday.create": "Thêm ngày lễ",
  "holiday.delete": "Xóa ngày lễ",
  "service.create": "Thêm dịch vụ",
  "service.update": "Sửa dịch vụ",
  "service.delete": "Xóa dịch vụ",
  "settings.update": "Đổi cài đặt",
  "review.approved": "Duyệt đánh giá",
  "review.hidden": "Ẩn đánh giá",
  "kb.create": "Thêm tài liệu tri thức",
  "kb.update": "Sửa tài liệu tri thức",
  "kb.delete": "Xóa tài liệu tri thức",
  list_ai_logs: "Xem danh sách nhật ký trợ lý AI",
  view_ai_log: "Xem hội thoại với trợ lý",
  list_appointments: "Xem danh sách lịch trong ngày",
  list_attention: "Xem danh sách Cần xử lý",
  view_queue: "Xem hàng đợi",
  view_appointment: "Xem lịch hẹn",
  search_appointment: "Tìm lịch hẹn",
  book_appointment: "Đặt lịch hộ",
  reschedule_appointment: "Đổi giờ hộ",
  cancel_appointment: "Hủy lịch hộ",
  check_in: "Check-in",
  view_patient: "Mở hồ sơ bệnh nhân",
  search_patient: "Tìm thấy hồ sơ bệnh nhân",
  reveal_phone: "Xem số điện thoại đầy đủ",
  record_services: "Ghi dịch vụ đã làm",
  view_billing: "Xem danh sách thu phí",
  create_payment: "Lập phiếu thu",
  cancel_payment: "Hủy mã QR thu phí",
  void_payment: "Hủy phiếu đã thu",
  qr_money_received: "Nhận tiền QR chưa khớp phiếu",
  update_patient: "Sửa hồ sơ người bệnh",
  restore_arrival: "Đưa lịch vắng mặt lại hàng đợi",
  excuse_no_show: "Gỡ lần vắng mặt",
  request_link: "Gửi yêu cầu nối hồ sơ",
  reject_link: "Từ chối nối hồ sơ",
  list_link_requests: "Xem yêu cầu nối hồ sơ",
  record_result: "Ghi kết quả khám",
  view_result: "Xem kết quả khám",
  view_history: "Xem các lần khám trước",
  link_patient: "Nối hồ sơ vào tài khoản",
  unlink_patient: "Gỡ hồ sơ khỏi tài khoản",
  lookup_account: "Tìm tài khoản để nối hồ sơ",
};

const entities = [
  { value: "all", label: "Mọi đối tượng" },
  { value: "account", label: "Tài khoản" },
  { value: "patient", label: "Hồ sơ bệnh nhân" },
  { value: "appointment", label: "Lịch hẹn" },
  { value: "doctor", label: "Bác sĩ" },
  { value: "service", label: "Bảng giá" },
  { value: "holiday", label: "Ngày lễ" },
  { value: "review", label: "Đánh giá" },
  { value: "kb_document", label: "Kho tri thức" },
  { value: "conversation", label: "Hội thoại AI" },
  { value: "setting", label: "Cài đặt" },
];
const periods = [
  { value: "1", label: "24 giờ qua" },
  { value: "7", label: "7 ngày qua" },
  { value: "30", label: "30 ngày qua" },
  { value: "90", label: "90 ngày qua" },
];

/** Xem cả danh sách thì không có một đối tượng cụ thể, mã máy chủ ghi kèm không giúp gì cho người đọc. */
const listIds = new Set(["list", "attention", "queue", "search"]);

const labelOf = (item: AuditItem) => actionLabels[item.action] ?? item.action;
const entityOf = (item: AuditItem) => entities.find(({ value }) => value === item.entity)?.label ?? item.entity;

function Actor({ item }: { item: AuditItem }) {
  return (
    <span>
      <span className="block font-medium text-ink">{item.actor_name ?? "Tài khoản đã xóa"}</span>
      <span className="block text-13 text-ink-muted">{roleLabels[item.actor_role]}</span>
    </span>
  );
}

function Target({ item }: { item: AuditItem }) {
  return (
    <span>
      <span className="block">{item.target_name ?? entityOf(item)}</span>
      {!listIds.has(item.entity_id) && <span className="block text-13 break-all text-ink-muted">{item.entity_id}</span>}
    </span>
  );
}

function Changes({ item }: { item: AuditItem }) {
  const changes = auditChanges(item);
  if (changes.length === 0) return null;
  return (
    <ul className="flex flex-col gap-1 text-sm" data-testid="audit-changes">
      {changes.map(({ label, before, after }) => (
        <li key={label} className="wrap-break-word">
          <span className="text-ink-muted">{label}: </span>
          {before !== null && (
            <>
              <span className="sr-only">từ </span>
              <span className="text-ink-muted tabular-nums">{before}</span>
              <span aria-hidden> → </span>
              <span className="sr-only"> thành </span>
            </>
          )}
          <span className="font-medium text-ink tabular-nums">{after}</span>
        </li>
      ))}
    </ul>
  );
}

export function AuditLogs() {
  const [entity, setEntity] = useState("all");
  const [days, setDays] = useState("7");
  const [page, setPage] = useState(1);
  const query = useQuery({
    queryKey: [...ADMIN_KEY, "audit-logs", { entity, days, page }],
    queryFn: ({ signal }) => api.get("/admin/audit-logs", { query: { entity: entity === "all" ? null : entity, days: Number(days), page }, signal }),
    placeholderData: keepPreviousData,
  });
  const change = (set: (value: string) => void) => (value: string) => {
    set(value);
    setPage(1);
  };
  return (
    <>
      <PageHeader title="Nhật ký thao tác" icon={History} tone="teal" description="Ai đã làm gì, lúc nào. Nhật ký chỉ đọc, không sửa hay xóa được" />
      <div className="mt-6 mb-4 grid grid-cols-1 gap-3 sm:grid-cols-[16rem_12rem]">
        <Select aria-label="Đối tượng" value={entity} onValueChange={change(setEntity)} options={entities} />
        <Select aria-label="Khoảng thời gian" value={days} onValueChange={change(setDays)} options={periods} />
      </div>
      {query.isLoadingError ? (
        <ErrorState error={query.error} onRetry={() => void query.refetch()} retrying={query.isFetching} className="rounded-16 border border-line bg-surface" />
      ) : (
        <>
          <DataTable
            caption="Nhật ký thao tác"
            loading={query.isPending}
            rows={query.data?.items ?? []}
            rowKey={(row) => row.id}
            columns={[
              { key: "at", header: "Lúc", nowrap: true, cell: (row) => <span className="tabular-nums">{formatDateTime(row.at)}</span> },
              { key: "actor", header: "Người làm", cell: (row) => <Actor item={row} /> },
              { key: "action", header: "Thao tác", strong: true, cell: labelOf },
              { key: "target", header: "Đối tượng", cell: (row) => <Target item={row} /> },
              { key: "changes", header: "Thay đổi", cell: (row) => <Changes item={row} /> },
            ]}
            renderCard={(row) => (
              <article className="rounded-16 border border-line bg-surface p-4 text-sm shadow-xs">
                <p className="font-medium">{labelOf(row)}</p>
                <p className="mt-1 text-13 text-ink-muted tabular-nums">{formatDateTime(row.at)}</p>
                <div className="mt-3 grid grid-cols-2 gap-3 border-t border-line pt-3">
                  <Actor item={row} />
                  <Target item={row} />
                </div>
                <div className="mt-3 empty:hidden">
                  <Changes item={row} />
                </div>
              </article>
            )}
            empty={<EmptyState icon={History} title="Chưa có thao tác nào" description="Thử chọn khoảng thời gian dài hơn." />}
          />
          {query.data && <Pagination className="mt-4" page={query.data.page} pageSize={query.data.page_size} total={query.data.total} onPageChange={setPage} unit="thao tác" />}
        </>
      )}
    </>
  );
}
