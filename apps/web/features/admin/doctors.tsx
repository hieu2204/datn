"use client";

import { CalendarOff, CircleOff, PencilLine, Plus, Search, Shield, Stethoscope } from "lucide-react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { DoctorAvatar } from "@/components/domain/doctor-card";
import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { DataTable } from "@/components/ui/table";
import { Tabs } from "@/components/ui/tabs";
import { useDepartments } from "@/features/staff/queries";
import { api } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { formatDayMonth, formatMoney, formatWeekdayNumber } from "@/lib/format";
import { leaveSessionLabels, sessionLabels } from "@/lib/labels";
import { AddDoctor } from "./add-doctor";
import { Departments } from "./departments";
import { DoctorEditor } from "./doctor-editor";
import { Holidays } from "./holidays";
import { DOCTORS_KEY, hasShift, type AdminDoctor, type ShiftKey } from "./shared";

type View = "doctors" | "departments" | "holidays";

export function Doctors() {
  const [view, setView] = useState<View>("doctors");
  return (
    <>
      <PageHeader title="Bác sĩ và lịch làm việc" icon={Stethoscope} tone="teal" description="Phí khám, ca làm trong tuần, ngày nghỉ của bác sĩ và ngày lễ của bệnh viện" />
      <Tabs<View>
        aria-label="Phần quản lý"
        className="mt-4"
        value={view}
        onValueChange={setView}
        items={[
          { value: "doctors", label: "Bác sĩ", content: <DoctorList /> },
          { value: "departments", label: "Chuyên khoa", content: <Departments /> },
          { value: "holidays", label: "Ngày lễ", content: <Holidays /> },
        ]}
      />
    </>
  );
}

function DoctorList() {
  const departments = useDepartments();
  const [draft, setDraft] = useState("");
  const [q, setQ] = useState("");
  const [department, setDepartment] = useState("all");
  const [page, setPage] = useState(1);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const query = useQuery({
    queryKey: [...DOCTORS_KEY, { q, department, page }],
    queryFn: ({ signal }) => api.get("/admin/doctors", { query: { q: q || null, department_id: department === "all" ? null : department, page }, signal }),
    placeholderData: keepPreviousData,
  });
  // Lấy từ danh sách mới nhất để hộp sửa thấy ngay ca và ngày nghỉ vừa lưu.
  const editing = query.data?.items.find((item) => item.id === editingId) ?? null;

  return (
    <>
      <div className="mb-4 flex justify-end">
        <Button onClick={() => setAdding(true)} data-testid="them-bac-si">
          <Plus aria-hidden />
          Thêm bác sĩ
        </Button>
      </div>
      <form
        role="search"
        className="mb-4 grid grid-cols-1 gap-3 sm:grid-cols-[minmax(0,1fr)_16rem_auto]"
        onSubmit={(event) => {
          event.preventDefault();
          setQ(draft.trim());
          setPage(1);
        }}
      >
        <Input type="search" aria-label="Tìm bác sĩ" icon={<Search />} placeholder="Tìm theo tên bác sĩ" value={draft} maxLength={100} onChange={(event) => setDraft(event.target.value)} />
        <Select
          aria-label="Chuyên khoa"
          value={department}
          onValueChange={(next) => {
            setDepartment(next);
            setPage(1);
          }}
          options={[{ value: "all", label: "Tất cả chuyên khoa" }, ...(departments.data?.items ?? []).map((item) => ({ value: item.id, label: item.name }))]}
        />
        <Button type="submit" variant="secondary" className="h-11 lg:h-11">
          Tìm
        </Button>
      </form>
      {query.isLoadingError ? (
        <ErrorState error={query.error} onRetry={() => void query.refetch()} retrying={query.isFetching} className="rounded-16 border border-line bg-surface" />
      ) : (
        <div className={cn("transition-opacity", query.isPlaceholderData && "opacity-60")}>
          <DataTable
            caption="Danh sách bác sĩ"
            loading={query.isPending}
            rows={query.data?.items ?? []}
            rowKey={(row) => row.id}
            columns={[
              { key: "doctor", header: "Bác sĩ", cell: (row) => <DoctorSummary doctor={row} /> },
              { key: "shifts", header: "Ca trong tuần", cell: (row) => <ShiftStrip shifts={row.shifts} /> },
              { key: "leaves", header: "Nghỉ sắp tới", cell: (row) => <LeaveSummary leaves={row.upcoming_leaves} /> },
              { key: "fee", header: "Phí khám", align: "right", nowrap: true, strong: true, cell: (row) => <span className="tabular-nums">{formatMoney(row.fee)}</span> },
              { key: "state", header: "Trạng thái", cell: (row) => <DoctorState doctor={row} /> },
              {
                key: "edit",
                header: <span className="sr-only">Thao tác</span>,
                align: "right",
                cell: (row) => (
                  <Button variant="secondary" size="sm" aria-label={`Sửa ${row.display_name}`} data-testid={`sua-${row.id}`} onClick={() => setEditingId(row.id)}>
                    <PencilLine aria-hidden />
                    Sửa
                  </Button>
                ),
              },
            ]}
            renderCard={(row) => (
              <article className="rounded-16 border border-line bg-surface p-4 shadow-xs">
                <DoctorSummary doctor={row} />
                <div className="mt-4 flex items-end justify-between gap-3">
                  <ShiftStrip shifts={row.shifts} />
                  <span className="font-semibold tabular-nums">{formatMoney(row.fee)}</span>
                </div>
                <div className="mt-4 *:flex-row *:items-center *:gap-3">
                  <DoctorState doctor={row} />
                </div>
                {row.upcoming_leaves.length > 0 && (
                  <div className="mt-3 text-sm">
                    <LeaveSummary leaves={row.upcoming_leaves} />
                  </div>
                )}
                <Button variant="secondary" fullWidth className="mt-4" onClick={() => setEditingId(row.id)}>
                  <PencilLine aria-hidden />
                  Sửa
                </Button>
              </article>
            )}
            empty={<EmptyState icon={Stethoscope} title="Không có bác sĩ phù hợp" description="Thử tên khác hoặc bỏ lọc chuyên khoa." />}
          />
          {query.data && <Pagination className="mt-4" page={query.data.page} pageSize={query.data.page_size} total={query.data.total} onPageChange={setPage} unit="bác sĩ" />}
        </div>
      )}
      <DoctorEditor doctor={editing} onClose={() => setEditingId(null)} />
      <AddDoctor
        open={adding}
        onClose={() => setAdding(false)}
        onCreated={(doctor) => {
          setAdding(false);
          // Lọc đúng tên để thấy ngay dòng mới và bấm Sửa xếp ca.
          setDraft(doctor.display_name);
          setQ(doctor.display_name);
          setDepartment("all");
          setPage(1);
        }}
      />
    </>
  );
}

function DoctorSummary({ doctor }: { doctor: AdminDoctor }) {
  return (
    <span className="flex min-w-0 items-center gap-3">
      <DoctorAvatar doctor={doctor} size="md" className={cn(!doctor.active && "grayscale")} />
      <span className="min-w-0">
        <span className="block font-medium text-ink">{doctor.display_name}</span>
        <span className="block text-13 text-ink-muted">
          {doctor.department.name} · {doctor.room}
        </span>
      </span>
    </span>
  );
}

function DoctorState({ doctor }: { doctor: AdminDoctor }) {
  return (
    <span className="flex flex-col items-start gap-1">
      {doctor.active ? (
        <Badge tone="success">Đang nhận khám</Badge>
      ) : (
        <Badge>
          <CircleOff aria-hidden />
          Tạm ngưng
        </Badge>
      )}
      {doctor.accepts_bhyt && (
        <span className="flex items-center gap-1 pl-1 text-xs text-ink-muted">
          <Shield aria-hidden className="size-3" />
          Nhận BHYT
        </span>
      )}
    </span>
  );
}

/** Hai hàng Sáng/Chiều, bảy cột ngày; ô đậm là có ca. */
function ShiftStrip({ shifts }: { shifts: readonly ShiftKey[] }) {
  const text = (["morning", "afternoon"] as const)
    .map((session) => {
      const days = [1, 2, 3, 4, 5, 6, 7].filter((weekday) => hasShift(shifts, weekday, session)).map((weekday) => formatWeekdayNumber(weekday, "short"));
      return `${sessionLabels[session]}: ${days.join(", ") || "không có"}`;
    })
    .join(". ");
  return (
    <span className="inline-block">
      <span className="sr-only">{text}</span>
      <span aria-hidden title={text} className="grid grid-cols-7 gap-1 text-center text-xs text-ink-muted">
        {[1, 2, 3, 4, 5, 6, 7].map((weekday) => (
          <span key={weekday} className="w-6">
            {formatWeekdayNumber(weekday, "short")}
          </span>
        ))}
        {(["morning", "afternoon"] as const).flatMap((session) =>
          [1, 2, 3, 4, 5, 6, 7].map((weekday) => (
            <span key={`${session}-${weekday}`} className={cn("h-2.5 rounded-[3px]", hasShift(shifts, weekday, session) ? "bg-teal-600" : "border border-line bg-muted")} />
          )),
        )}
      </span>
    </span>
  );
}

function LeaveSummary({ leaves }: { leaves: AdminDoctor["upcoming_leaves"] }) {
  const [next] = leaves;
  if (!next) return <span className="text-13 text-ink-muted">Không có</span>;
  return (
    <span className="flex items-start gap-2 text-13">
      <CalendarOff aria-hidden className="mt-0.5 size-4 shrink-0 text-warning" />
      <span>
        <span className="font-medium text-ink">{formatDayMonth(next.date)}</span> · {leaveSessionLabels[next.session]}
        {leaves.length > 1 && <span className="block">và {leaves.length - 1} ngày khác</span>}
      </span>
    </span>
  );
}
