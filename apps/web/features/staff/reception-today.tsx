"use client";

import { ArrowRight, CalendarCheck2, CalendarX2, Plus, QrCode, SearchX, X } from "lucide-react";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { PageHeader } from "@/components/layout/page-header";
import { StatCard } from "@/components/domain/stat-card";
import { Button } from "@/components/ui/button";
import { ChipGroup } from "@/components/ui/chip";
import { SearchInput } from "@/components/ui/input";
import { Pagination } from "@/components/ui/pagination";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { DataTable, type Column } from "@/components/ui/table";
import type { AppointmentStatus, StaffAppointment } from "@/lib/api/types";
import type { ApiResponse } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { formatDateLong, formatDayMonth, formatTime, toDateStr } from "@/lib/format";
import { appointmentStatusLabels } from "@/lib/labels";
import { CancelVisit } from "./cancel-visit";
import { QuickActions } from "./actions";
import { FixNoShow } from "./fix-no-show";
import { ChannelLabel, DoctorCell, LiveStatus, PatientCell } from "./cells";
import { RescheduleVisit } from "./reschedule-visit";
import { useAppointmentSearch, useDayAppointments, useToday } from "./queries";

type DayStats = ApiResponse<"get", "/staff/appointments">["stats"];
type StatusFilter = AppointmentStatus | "all";

const PAGE_SIZE = 20;

export function ReceptionToday() {
  const [draft, setDraft] = useState("");
  const [q, setQ] = useState("");
  const [status, setStatus] = useState<StatusFilter>("all");
  const [page, setPage] = useState(1);
  const day = useDayAppointments({ status: status === "all" ? null : status, page, page_size: PAGE_SIZE });
  const search = useAppointmentSearch(q);
  const stats = day.data?.stats;

  const clear = () => {
    setDraft("");
    setQ("");
  };

  return (
    <>
      <PageHeader
        title="Tiếp nhận hôm nay"
        icon={CalendarCheck2}
        tone="teal"
        description={day.data ? `${formatDateLong(day.data.date)} · Tự cập nhật mỗi 15 giây` : "Đang tải lịch trong ngày"}
        actions={
          <>
            <Button variant="secondary" asChild>
              <Link href="/le-tan/check-in">
                <QrCode aria-hidden />
                Check-in QR
              </Link>
            </Button>
            <Button variant="secondary" asChild className="group">
              <Link href="/le-tan/hang-doi">
                Hàng đợi
                <ArrowRight aria-hidden className="transition-transform group-hover:translate-x-0.5" />
              </Link>
            </Button>
            <Button asChild>
              <Link href="/le-tan/dat-ho">
                <Plus aria-hidden />
                Đặt lịch hộ
              </Link>
            </Button>
          </>
        }
      />

      <form
        role="search"
        className="mt-6 flex gap-2.5"
        onSubmit={(event) => {
          event.preventDefault();
          setQ(draft.trim());
        }}
      >
        <SearchInput
          aria-label="Tìm lịch hẹn"
          placeholder="Mã lịch, số điện thoại hoặc họ tên"
          value={draft}
          maxLength={100}
          onChange={(event) => {
            setDraft(event.target.value);
            if (!event.target.value) setQ("");
          }}
          className="shadow-xs"
        />
        <Button type="submit" variant="secondary" className="h-11 lg:h-11" disabled={!draft.trim()} loading={search.isFetching}>
          Tìm
        </Button>
      </form>

      {q ? (
        <section aria-label="Kết quả tìm kiếm" className="mt-6">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-lg font-semibold" aria-live="polite">
              {search.data ? `${search.data.items.length} lịch hẹn khớp “${q}”` : `Đang tìm “${q}”`}
            </h2>
            <Button variant="ghost" onClick={clear}>
              <X aria-hidden />
              Về lịch hôm nay
            </Button>
          </div>
          {search.isError ? (
            <ErrorState error={search.error} onRetry={() => void search.refetch()} retrying={search.isFetching} className="rounded-16 border border-line bg-surface" />
          ) : (
            <AppointmentTable
              rows={search.data?.items ?? []}
              loading={search.isPending}
              showDate
              caption="Lịch hẹn tìm được"
              empty={
                <EmptyState
                  icon={SearchX}
                  title="Không có lịch hẹn nào khớp"
                  description="Kiểm tra lại mã lịch, hoặc thử số điện thoại đầy đủ và họ tên không dấu."
                  action={
                    <Button asChild variant="secondary">
                      <Link href="/le-tan/tra-cuu">Tra cứu hồ sơ bệnh nhân</Link>
                    </Button>
                  }
                />
              }
            />
          )}
        </section>
      ) : (
        <>
          <Stats stats={stats} failed={day.isLoadingError} />
          <section aria-label="Danh sách lịch hẹn hôm nay" className="mt-6">
            {stats && (
              <ChipGroup<StatusFilter>
                aria-label="Lọc theo trạng thái"
                className="mb-4 max-sm:-mx-4 max-sm:flex-nowrap max-sm:overflow-x-auto max-sm:px-4 max-sm:py-0.5 max-sm:scrollbar-none"
                value={status}
                onValueChange={(next) => {
                  setStatus(next);
                  setPage(1);
                }}
                options={[
                  { value: "all", label: `Tất cả ${stats.total + stats.cancelled}` },
                  ...(["confirmed", "checked_in", "in_progress", "completed", "no_show", "cancelled"] as const).map((value) => ({
                    value,
                    label: `${appointmentStatusLabels[value]} ${stats[value]}`,
                  })),
                ]}
              />
            )}
            {day.isLoadingError ? (
              <ErrorState error={day.error} onRetry={() => void day.refetch()} retrying={day.isFetching} className="rounded-16 border border-line bg-surface" />
            ) : (
              <div className={cn("transition-opacity", day.isPlaceholderData && "opacity-60")}>
                <AppointmentTable
                  rows={day.data?.items ?? []}
                  loading={day.isPending}
                  caption="Lịch hẹn hôm nay"
                  empty={
                    <EmptyState
                      icon={CalendarX2}
                      title={status === "all" ? "Hôm nay chưa có lịch hẹn" : `Không có lịch ở trạng thái “${appointmentStatusLabels[status]}”`}
                      description={status === "all" ? "Lịch mới từ web, trợ lý AI và quầy sẽ hiện ở đây." : undefined}
                    />
                  }
                />
                {day.data && <Pagination className="mt-4" page={day.data.page} pageSize={day.data.page_size} total={day.data.total} onPageChange={setPage} unit="lịch hẹn" />}
              </div>
            )}
          </section>
        </>
      )}
    </>
  );
}

function Stats({ stats, failed }: { stats: DayStats | undefined; failed: boolean }) {
  if (failed) return null;
  const grid = "mt-6 grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4";
  if (!stats) {
    return (
      <div className={grid}>
        {[0, 1, 2, 3].map((index) => (
          <Skeleton key={index} className="h-30 rounded-16" />
        ))}
      </div>
    );
  }
  const { by_channel: channel, total } = stats;
  const arrived = stats.checked_in + stats.in_progress + stats.completed;
  return (
    <div className={grid}>
      <StatCard emphasis label="Tổng lịch hôm nay" value={total} hint={`Không tính lịch đã hủy · ${channel.web} web · ${channel.ai_chat} trợ lý AI · ${channel.counter} tại quầy`} />
      <StatCard label="Đã đến" value={arrived} hint={`${stats.checked_in} đang đợi vào khám`} progress={{ value: arrived, max: total, tone: "teal" }} />
      <StatCard label="Chưa đến" value={stats.confirmed} hint="Chưa check-in" progress={{ value: stats.confirmed, max: total }} />
      <StatCard label="Vắng mặt" value={stats.no_show} hint="Quá hạn check-in" progress={{ value: stats.no_show, max: total, tone: "accent" }} />
    </div>
  );
}

interface AppointmentTableProps {
  rows: readonly StaffAppointment[];
  loading: boolean;
  caption: string;
  empty: ReactNode;
  /** Kết quả tìm kiếm và lịch sử có thể khác ngày nên cần hiện cả ngày. */
  showDate?: boolean;
  hidePatient?: boolean;
}

/** Bảng lịch hẹn của lễ tân. Không có cột lý do khám: API luôn trả null cho vai trò này. */
export function AppointmentTable({ rows, loading, caption, empty, showDate = false, hidePatient = false }: AppointmentTableProps) {
  const today = useToday();
  const dayText = (iso: string) => (toDateStr(iso) === today ? "Hôm nay" : formatDayMonth(iso));
  const columns: Column<StaffAppointment>[] = [
    {
      key: "time",
      header: "Giờ",
      strong: true,
      nowrap: true,
      cell: (row) => (
        <span className="tabular-nums">
          {formatTime(row.starts_at)}
          {showDate && <span className="block text-13 font-normal text-ink-muted">{dayText(row.starts_at)}</span>}
        </span>
      ),
    },
    // Màn hẹp bỏ bớt cột phụ để nút thao tác không bị đẩy ra ngoài khung; mã lịch khi đó nằm dưới tên.
    { key: "code", header: "Mã lịch", nowrap: true, className: hidePatient ? undefined : "max-[90rem]:hidden", cell: (row) => <span className="tabular-nums">{row.code}</span> },
    ...(hidePatient ? [] : [{
            key: "patient",
            header: "Bệnh nhân",
            nowrap: true,
            cell: (row: StaffAppointment) => (
              <>
                <PatientCell patient={row.patient} linked />
                <span className="block text-13 tabular-nums min-[90rem]:hidden">{row.code}</span>
              </>
            ),
          }]),
    { key: "doctor", header: "Bác sĩ · Khoa", cell: (row) => <DoctorCell doctor={row.doctor} /> },
    ...(hidePatient ? [] : [{ key: "channel", header: "Kênh", className: "max-[90rem]:hidden", cell: (row: StaffAppointment) => <ChannelLabel channel={row.channel} /> }]),
    { key: "status", header: "Trạng thái", cell: (row) => <LiveStatus appointment={row} /> },
    { key: "actions", header: "Thao tác", nowrap: true, cell: (row) => (row.allowed_actions.length > 0 ? (
          <span className="flex flex-col items-start gap-1 xl:flex-row xl:items-center">
            <span className="flex items-center gap-2">
              <QuickActions appointment={row} />
            </span>
            <span className="flex items-center gap-1 empty:hidden">
              <RescheduleVisit appointment={row} />
              <CancelVisit appointment={row} />
              <FixNoShow appointment={row} />
            </span>
          </span>
        ) : (
          <span aria-label="Không có thao tác">–</span>
        )) },
  ];
  return (
    <DataTable
      columns={columns}
      rows={rows}
      rowKey={(row) => row.code}
      caption={caption}
      loading={loading}
      empty={empty}
      skeletonRows={7}
      rowClassName={(row) => (row.status === "in_progress" ? "bg-warning-bg/40" : undefined)}
      renderCard={(row) => (
        <article className="rounded-16 border border-line bg-surface p-4 shadow-xs">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-start gap-3">
              <p className="min-w-14 rounded-8 bg-primary-50 px-2 py-1.5 text-center font-semibold text-primary-700 tabular-nums">
                {formatTime(row.starts_at)}
                {showDate && <span className="block text-xs font-medium whitespace-nowrap">{dayText(row.starts_at)}</span>}
              </p>
              {hidePatient ? <p className="text-13 whitespace-nowrap text-ink-muted tabular-nums">{row.code}</p> : <PatientCell patient={row.patient} linked />}
            </div>
            <LiveStatus appointment={row} />
          </div>
          <div className="mt-3 border-t border-line pt-3 text-sm">
            <DoctorCell doctor={row.doctor} />
          </div>
          <div className="mt-3 flex items-center justify-between gap-3 text-13 text-ink-muted">
            {!hidePatient && <span className="tabular-nums">{row.code}</span>}
            <ChannelLabel channel={row.channel} />
          </div>
          {row.allowed_actions.length > 0 && (
            <div className="mt-3 flex flex-col gap-2 *:w-full">
              <QuickActions appointment={row} size="md" fullWidth />
              <RescheduleVisit appointment={row} size="md" variant="secondary" />
              <CancelVisit appointment={row} size="md" />
              <FixNoShow appointment={row} size="md" />
            </div>
          )}
        </article>
      )}
    />
  );
}
