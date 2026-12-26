"use client";

import { ArrowRight, Bot, Download, MessageCircle, MessagesSquare, ShieldCheck, TriangleAlert, Wrench } from "lucide-react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { EngineBadge, TriageBadge } from "@/components/domain/status-badge";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { InfoList } from "@/components/ui/info-list";
import { SearchInput } from "@/components/ui/input";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { api, type ApiResponse } from "@/lib/api/client";
import type { Schema } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { formatDateTime, formatNumber, formatTime } from "@/lib/format";
import { ADMIN_KEY, formatUsd } from "./shared";

type Result = Schema<"AiLogResult">;
type LogItem = Schema<"AiLogItem">;
type LogDetail = ApiResponse<"get", "/admin/ai-logs/{conversation_id}">;
type ToolItem = Schema<"AiLogTool">;

const results: { value: Result; label: string }[] = [
  { value: "all", label: "Tất cả" },
  { value: "tool_error", label: "Có công cụ lỗi" },
  { value: "red", label: "Khẩn cấp" },
  { value: "booked", label: "Đã đặt lịch" },
];
const periods = ["1", "7", "30", "90"].map((value) => ({ value, label: value === "1" ? "Hôm nay" : `${value} ngày qua` }));

export function AiLogs() {
  const [draft, setDraft] = useState("");
  const [filter, setFilter] = useState({ q: "", result: "all" as Result, days: "7", page: 1 });
  const [selected, setSelected] = useState<string | null>(null);
  const detailRef = useRef<HTMLDivElement>(null);
  const query = useQuery({
    queryKey: [...ADMIN_KEY, "ai-logs", filter],
    queryFn: ({ signal }) => api.get("/admin/ai-logs", { query: { ...filter, q: filter.q || null, days: Number(filter.days) }, signal }),
    placeholderData: keepPreviousData,
  });
  const apply = (patch: Partial<typeof filter>) => setFilter((current) => ({ ...current, page: 1, ...patch }));

  return (
    <>
      <PageHeader title="Nhật ký trợ lý AI" icon={MessageCircle} tone="teal" description="Xem lại từng cuộc trò chuyện, công cụ đã gọi và chi phí" />
      <form
        role="search"
        className="mt-6 grid grid-cols-1 items-end gap-3 sm:grid-cols-2 lg:grid-cols-[minmax(0,1fr)_16rem_16rem]"
        onSubmit={(event) => {
          event.preventDefault();
          apply({ q: draft.trim() });
        }}
      >
        <SearchInput
          aria-label="Tìm cuộc trò chuyện"
          placeholder="Tìm nội dung hoặc mã"
          value={draft}
          maxLength={100}
          onChange={(event) => {
            setDraft(event.target.value);
            if (!event.target.value) apply({ q: "" });
          }}
          className="sm:max-lg:col-span-2"
        />
        <Field label="Kết quả">
          <Select value={filter.result} onValueChange={(result) => apply({ result })} options={results} />
        </Field>
        <Field label="Thời gian">
          <Select value={filter.days} onValueChange={(days) => apply({ days })} options={periods} />
        </Field>
      </form>

      <div className="mt-5 grid grid-cols-1 items-start gap-5 lg:grid-cols-[18rem_minmax(0,1fr)]">
        <section aria-label="Cuộc trò chuyện" className="min-w-0">
          {query.isLoadingError ? (
            <ErrorState error={query.error} onRetry={() => void query.refetch()} retrying={query.isFetching} className="rounded-16 border border-line bg-surface" />
          ) : query.isPending ? (
            <LoadingRegion className="flex flex-col gap-2">
              {[0, 1, 2, 3, 4].map((index) => (
                <Skeleton key={index} className="h-16 rounded-md" />
              ))}
            </LoadingRegion>
          ) : query.data.items.length === 0 ? (
            <EmptyState icon={MessagesSquare} title="Không có cuộc trò chuyện" description="Thử mở rộng thời gian hoặc bỏ lọc kết quả." className="rounded-16 border border-line bg-surface" />
          ) : (
            <div className={cn("transition-opacity", query.isPlaceholderData && "opacity-60")}>
              <ul className="divide-y divide-line overflow-hidden rounded-16 border border-line bg-surface shadow-xs">
                {query.data.items.map((item) => (
                  <li key={item.id}>
                    <LogRow
                      item={item}
                      selected={item.id === selected}
                      onSelect={() => {
                        setSelected(item.id);
                        if (window.matchMedia("(max-width: 1023px)").matches) requestAnimationFrame(() => detailRef.current?.scrollIntoView({ block: "start", behavior: "smooth" }));
                      }}
                    />
                  </li>
                ))}
              </ul>
              <Pagination className="mt-4 sm:flex-col" page={query.data.page} pageSize={query.data.page_size} total={query.data.total} onPageChange={(page) => apply({ page })} unit="cuộc" />
            </div>
          )}
        </section>
        <div ref={detailRef} className="min-w-0 scroll-mt-18">
          {selected ? (
            <LogView key={selected} id={selected} />
          ) : (
            <EmptyState icon={MessageCircle} title="Chọn một cuộc trò chuyện" description="Số điện thoại, email, CCCD và số thẻ BHYT trong nội dung đã được che. Mỗi lần mở đều được ghi nhật ký." className="rounded-lg border border-dashed border-line-strong bg-surface" />
          )}
        </div>
      </div>
    </>
  );
}

function LogRow({ item, selected, onSelect }: { item: LogItem; selected: boolean; onSelect: () => void }) {
  return (
    <button type="button" aria-pressed={selected} onClick={onSelect} className={cn("block w-full px-4 py-3 text-left transition-colors focus-visible:-outline-offset-2", selected ? "bg-primary-50" : "hover:bg-subtle")}>
      <span className="flex items-start justify-between gap-3">
        <span className="line-clamp-2 text-sm font-medium wrap-break-word">{item.title}</span>
        {item.tool_errors > 0 && (
          <span className="mt-0.5 shrink-0 text-danger" title={`${item.tool_errors} công cụ lỗi`}>
            <TriangleAlert aria-hidden className="size-4" />
            <span className="sr-only">{item.tool_errors} công cụ lỗi</span>
          </span>
        )}
      </span>
      <span className="mt-1 block text-13 text-ink-muted">
        {item.who} · {item.turns} lượt · {item.tool_calls} công cụ
      </span>
      <span className="mt-1.5 flex flex-wrap items-center gap-2 text-13 text-ink-muted tabular-nums">
        {formatDateTime(item.created_at)}
        {item.triage_level !== "normal" && <TriageBadge level={item.triage_level} />}
      </span>
    </button>
  );
}

function LogView({ id }: { id: string }) {
  const query = useQuery({
    queryKey: [...ADMIN_KEY, "ai-log", id],
    queryFn: ({ signal }) => api.get("/admin/ai-logs/{conversation_id}", { params: { conversation_id: id }, signal }),
    // Mỗi lần gọi là một dòng nhật ký truy cập nên không tự tải lại.
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });
  if (query.isPending) {
    return (
      <LoadingRegion>
        <Skeleton className="h-[30rem] rounded-lg" />
      </LoadingRegion>
    );
  }
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} className="rounded-lg border border-line bg-surface" />;
  const log = query.data;
  return (
    <div className="grid animate-fade-in items-start gap-5 min-[90rem]:grid-cols-[minmax(0,1fr)_17rem]">
      <Card radius="lg" className="min-w-0 min-[90rem]:order-first">
        <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <h2 className="text-lg font-semibold wrap-break-word">{log.title}</h2>
            <p className="text-13 text-ink-muted">
              {log.id.slice(0, 8)}… · {log.who}
              {log.items[0] && ` · ${formatDateTime(log.items[0].at)}`}
            </p>
          </div>
          <EngineBadge engine={log.engine} />
        </div>
        <ol className="flex flex-col gap-3">
          {log.items.map((item, index) => (
            <li key={index}>{item.type === "tool" ? <ToolBlock tool={item} /> : <Bubble role={item.role} content={item.content} at={item.at} />}</li>
          ))}
        </ol>
      </Card>
      <Facts log={log} />
    </div>
  );
}

function Facts({ log }: { log: LogDetail }) {
  return (
    <Card radius="lg" className="max-[90rem]:order-first">
      <h2 className="mb-4 text-lg font-semibold">Thông số</h2>
      <InfoList
        className="gap-x-10 sm:max-[90rem]:grid sm:max-[90rem]:grid-cols-2"
        items={[
          { label: "Model", value: log.model ?? "Không dùng model" },
          { label: "Effort", value: log.effort },
          { label: "Lượt", value: formatNumber(log.turns) },
          { label: "Công cụ", value: `${log.tool_calls}${log.tool_errors > 0 ? ` (${log.tool_errors} lỗi)` : ""}` },
          { label: "Token vào", value: formatNumber(log.input_tokens) },
          { label: "Token ra", value: formatNumber(log.output_tokens) },
          { label: "Chi phí", value: formatUsd(log.cost_usd) },
          { label: "Đã đặt lịch", value: log.booked_code ?? "Không" },
        ]}
      />
      <Button variant="secondary" fullWidth className="mt-5" onClick={() => downloadJson(log)}>
        <Download aria-hidden />
        Xuất JSON
      </Button>
      <p className="mt-3 flex items-start gap-1.5 text-13 text-ink-muted">
        <ShieldCheck aria-hidden className="mt-0.5 size-4 shrink-0" />
        Nội dung đã che thông tin cá nhân, cả trong tệp xuất ra.
      </p>
    </Card>
  );
}

function downloadJson(log: LogDetail) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(log, null, 2)], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `hoi-thoai-${log.id.slice(0, 8)}.json`;
  link.click();
  URL.revokeObjectURL(url);
}

function Bubble({ role, content, at }: { role: "user" | "assistant"; content: string; at: string }) {
  const mine = role === "user";
  return (
    <div className={cn("flex items-end gap-2.5", mine && "justify-end")}>
      {!mine && (
        <span aria-hidden className="flex size-8 shrink-0 items-center justify-center rounded-full bg-teal-50 text-teal-700">
          <Bot className="size-4.5" />
        </span>
      )}
      <div className={cn("max-w-[85%] rounded-16 px-4 py-3 text-sm", mine ? "rounded-br-sm bg-primary-600 text-on-primary" : "rounded-bl-sm border border-line bg-surface shadow-xs")}>
        <span className="sr-only">{mine ? "Người dùng: " : "Trợ lý: "}</span>
        <p className="whitespace-pre-line wrap-break-word">{content}</p>
        <time className={cn("mt-1 block text-xs tabular-nums", mine ? "text-on-primary" : "text-ink-muted")}>{formatTime(at)}</time>
      </div>
    </div>
  );
}

function ToolBlock({ tool }: { tool: ToolItem }) {
  return (
    <details className={cn("group rounded-md px-4 py-3 text-13", tool.ok ? "bg-muted" : "bg-danger-bg")}>
      {/* Bản rút gọn phải nằm trong summary: <details> đang đóng giấu mọi thứ bên ngoài nó. */}
      <summary className="list-none rounded-sm [&::-webkit-details-marker]:hidden">
        <span className="flex items-center gap-2">
          <Wrench aria-hidden className={cn("size-4 shrink-0", tool.ok ? "text-ink-muted" : "text-danger")} />
          <span className={cn("min-w-0 flex-1 truncate text-sm font-semibold", !tool.ok && "text-danger")}>{tool.name}</span>
          <span className="text-ink-muted tabular-nums">{formatNumber(tool.latency_ms)} ms</span>
          <ArrowRight aria-hidden className="size-4 text-ink-muted transition-transform group-open:rotate-90" />
        </span>
        <span className="mt-1.5 block truncate text-ink-muted group-open:hidden">{compact(tool.input)}</span>
        <span className={cn("mt-0.5 block truncate group-open:hidden", !tool.ok && "text-danger")}>→ {tool.ok ? compact(tool.output) : (tool.error_code ?? "Lỗi")}</span>
      </summary>
      <div className="mt-3 flex flex-col gap-2">
        <JsonBlock label="Đầu vào" value={tool.input} />
        <JsonBlock label={tool.ok ? "Kết quả" : `Lỗi ${tool.error_code ?? ""}`} value={tool.output} />
      </div>
    </details>
  );
}

const compact = (value: object) => JSON.stringify(value).slice(0, 240);

function JsonBlock({ label, value }: { label: string; value: object }) {
  return (
    <div>
      <p className="mb-1 font-medium text-ink-muted">{label}</p>
      <pre tabIndex={0} className="max-h-72 overflow-auto rounded-8 bg-surface p-3 text-xs whitespace-pre-wrap wrap-break-word">
        {JSON.stringify(value, null, 2)}
      </pre>
    </div>
  );
}
