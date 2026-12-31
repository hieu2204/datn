"use client";

import { ArrowRight, BookOpen, ChartColumn, Star, Wrench } from "lucide-react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";
import { KbStatusBadge } from "@/components/domain/status-badge";
import { StatCard } from "@/components/domain/stat-card";
import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { InfoList } from "@/components/ui/info-list";
import { Select } from "@/components/ui/select";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { DataTable } from "@/components/ui/table";
import { api, type ApiResponse } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { formatDate, formatDateTime, formatDayMonth, formatDecimal, formatNumber, formatTime, toDateStr } from "@/lib/format";
import { ChannelChart } from "./channel-chart";
import { Revenue } from "./revenue";
import { ADMIN_KEY, formatUsd } from "./shared";

type OverviewData = ApiResponse<"get", "/admin/overview">;

const periods = [7, 14, 30].map((days) => ({ value: String(days), label: `${days} ngày qua` }));

const percent = (part: number, whole: number) => `${formatDecimal(whole > 0 ? (part / whole) * 100 : 0, whole > 0 && (part * 100) % whole !== 0 ? 1 : 0)}%`;

/** Trang tổng quan chỉ liệt kê vài tài liệu đầu, còn lại xem ở Kho tri thức. */
const KB_ROWS = 6;

export function Overview() {
  const [days, setDays] = useState("7");
  const query = useQuery({
    queryKey: [...ADMIN_KEY, "overview", days],
    queryFn: ({ signal }) => api.get("/admin/overview", { query: { days: Number(days) }, signal }),
    placeholderData: keepPreviousData,
  });
  const data = query.data;
  // Chỉ cần tổng số nên lấy một dòng. Lỗi thì nút vẫn dùng được, chỉ không kèm số.
  const pendingReviews = useQuery({
    queryKey: [...ADMIN_KEY, "reviews", "pending-count"],
    queryFn: ({ signal }) => api.get("/admin/reviews", { query: { status: "pending", page_size: 1 }, signal }),
  }).data?.total;
  return (
    <>
      <PageHeader
        title="Tổng quan"
        icon={ChartColumn}
        tone="teal"
        description={data ? `${formatDayMonth(data.from)} – ${formatDate(data.to)} · Dữ liệu minh họa` : "Đang tải số liệu"}
        actions={
          <>
            <Select aria-label="Khoảng thời gian" value={days} onValueChange={setDays} options={periods} className="w-40 lg:h-10" />
            <Button variant="secondary" asChild>
              <Link href="/quan-tri/danh-gia">
                <Star aria-hidden />
                Kiểm duyệt đánh giá
                {pendingReviews ? (
                  <Badge tone="warning" size="sm" data-testid="pending-reviews">
                    {formatNumber(pendingReviews)} chờ duyệt
                  </Badge>
                ) : null}
              </Link>
            </Button>
          </>
        }
      />
      {query.isLoadingError ? (
        <ErrorState error={query.error} onRetry={() => void query.refetch()} retrying={query.isFetching} className="mt-6 rounded-16 border border-line bg-surface" />
      ) : !data ? (
        <LoadingRegion className="mt-6">
          <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
            {[0, 1, 2, 3].map((index) => (
              <Skeleton key={index} className="h-32 rounded-16" />
            ))}
          </div>
          <Skeleton className="mt-5 h-96 rounded-lg" />
        </LoadingRegion>
      ) : (
        <div className={cn("transition-opacity", query.isPlaceholderData && "opacity-60")}>
          <OverviewContent data={data} period={query.isPlaceholderData ? "" : days} />
          <Revenue days={days} />
        </div>
      )}
    </>
  );
}

function OverviewContent({ data: { appointments, by_day, ai, recent_tools, kb, to }, period }: { data: OverviewData; period: string }) {
  return (
    <>
      <div className="mt-6 grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
        <StatCard emphasis label="Lịch hẹn" value={formatNumber(appointments.total)} hint="Không tính lịch đã hủy" />
        <StatCard
          label="Đặt qua trợ lý AI"
          value={percent(appointments.ai_chat, appointments.total)}
          hint={`${formatNumber(appointments.ai_chat)} trên ${formatNumber(appointments.total)} lịch`}
          progress={{ value: appointments.ai_chat, max: appointments.total, tone: "teal" }}
        />
        <StatCard label="Tỷ lệ vắng mặt" value={percent(appointments.no_show, appointments.total)} hint={`${formatNumber(appointments.no_show)} lịch`} progress={{ value: appointments.no_show, max: appointments.total, tone: "accent" }} />
        <StatCard label="Chi phí Claude API" value={<span className="max-sm:text-2xl">{formatUsd(ai.cost_usd)}</span>} hint={`Giới hạn tháng: ${formatNumber(ai.monthly_budget_usd)} USD`} progress={{ value: ai.cost_usd, max: ai.monthly_budget_usd }} />
      </div>

      <div className="mt-5 grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,1fr)_21.5rem]">
        <ChannelChart days={by_day} />
        <Card radius="lg" className="flex flex-col">
          <h2 className="mb-5 text-lg font-semibold">Trợ lý AI{period && ` · ${period} ngày`}</h2>
          <InfoList
            className="mb-6 gap-4"
            items={[
              { label: "Cuộc trò chuyện", value: formatNumber(ai.conversations) },
              { label: "Lượt gọi công cụ", value: formatNumber(ai.tool_calls) },
              { label: "Tỷ lệ gọi công cụ lỗi", value: percent(ai.tool_errors, ai.tool_calls) },
              { label: "Công cụ phản hồi trung bình", value: ai.tool_calls > 0 ? formatLatency(ai.avg_latency_ms) : "Chưa có" },
              { label: "Câu hỏi không có tài liệu", value: formatNumber(ai.unanswered) },
            ]}
          />
          <Link href="/quan-tri/log-ai" className="group mt-auto flex min-h-11 shrink-0 items-center justify-center gap-2 rounded-md bg-teal-50 text-sm font-semibold text-teal-700 transition-colors hover:bg-teal-100">
            Xem nhật ký trợ lý AI
            <ArrowRight aria-hidden className="size-4 transition-transform group-hover:translate-x-1" />
          </Link>
        </Card>
      </div>

      <div className="mt-7 grid grid-cols-1 items-start gap-x-5 gap-y-7 xl:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
        <section aria-labelledby="cong-cu-gan-nhat" className="min-w-0">
          <h2 id="cong-cu-gan-nhat" className="mb-3 flex min-h-10 items-center text-lg font-semibold">
            Lượt gọi công cụ gần nhất
          </h2>
          <DataTable
            caption="Lượt gọi công cụ gần nhất"
            rows={recent_tools.map((tool, index) => ({ ...tool, index }))}
            rowKey={(row) => `${row.at}-${row.index}`}
            columns={[
              { key: "at", header: "Giờ", strong: true, nowrap: true, cell: (row) => (toDateStr(row.at) === to ? formatTime(row.at) : formatDateTime(row.at)) },
              { key: "name", header: "Công cụ", cell: (row) => row.name },
              { key: "ok", header: "Kết quả", cell: (row) => <Badge tone={row.ok ? "success" : "warning"}>{row.ok ? "OK" : (row.error_code ?? "Lỗi")}</Badge> },
              { key: "latency", header: "Độ trễ", nowrap: true, align: "right", cell: (row) => <span className="tabular-nums">{formatNumber(row.latency_ms)} ms</span> },
            ]}
            renderCard={(row) => (
              <div className="flex items-center justify-between gap-3 rounded-md border border-line bg-surface p-3.5 text-sm">
                <span className="min-w-0">
                  <span className="block truncate font-medium">{row.name}</span>
                  <span className="text-13 text-ink-muted tabular-nums">
                    {toDateStr(row.at) === to ? formatTime(row.at) : formatDateTime(row.at)} · {formatNumber(row.latency_ms)} ms
                  </span>
                </span>
                <Badge tone={row.ok ? "success" : "warning"}>{row.ok ? "OK" : (row.error_code ?? "Lỗi")}</Badge>
              </div>
            )}
            empty={<EmptyState icon={Wrench} title="Chưa có lượt gọi công cụ" description="Công cụ được gọi khi bệnh nhân hỏi trợ lý AI." className="py-9" />}
          />
        </section>
        <section aria-labelledby="kho-tri-thuc" className="min-w-0">
          <div className="mb-3 flex min-h-10 items-center justify-between gap-3">
            <h2 id="kho-tri-thuc" className="text-lg font-semibold">
              Kho tri thức
            </h2>
            <Button asChild variant="secondary">
              <Link href="/quan-tri/tri-thuc">{kb.length > KB_ROWS ? `Xem cả ${kb.length} tài liệu` : "Quản lý"}</Link>
            </Button>
          </div>
          <DataTable
            caption="Tài liệu trong kho tri thức"
            rows={kb.slice(0, KB_ROWS)}
            rowKey={(row) => row.id}
            columns={[
              { key: "title", header: "Tài liệu", strong: true, cell: (row) => row.title },
              { key: "chunks", header: "Đoạn", align: "right", cell: (row) => row.chunk_count },
              { key: "status", header: "Trạng thái", cell: (row) => <KbStatusBadge status={row.status} /> },
            ]}
            renderCard={(row) => (
              <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-2 rounded-md border border-line bg-surface p-3.5 text-sm">
                <span className="min-w-0 flex-1 basis-52">
                  <span className="block font-medium">{row.title}</span>
                  <span className="text-13 text-ink-muted tabular-nums">{row.chunk_count} đoạn</span>
                </span>
                <KbStatusBadge status={row.status} />
              </div>
            )}
            empty={<EmptyState icon={BookOpen} title="Kho tri thức đang trống" className="py-9" />}
          />
        </section>
      </div>
    </>
  );
}

function formatLatency(ms: number): string {
  return ms < 1000 ? `${formatNumber(ms)} ms` : `${formatDecimal(ms / 1000)} giây`;
}
