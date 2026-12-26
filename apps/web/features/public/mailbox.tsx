"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { ArrowLeft, Inbox, Mail, MailOpen, RefreshCw } from "lucide-react";
import { api, isApiError } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { useServerNow } from "@/lib/clock";
import { formatDateTime, formatRecent } from "@/lib/format";
import { mailKindLabels } from "@/lib/labels";
import type { Schema } from "@/lib/api/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Pagination } from "@/components/ui/pagination";
import { LoadingRegion, Skeleton, SkeletonText } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { useUrlParams } from "./use-url-params";

const REFRESH_MS = 5_000;
const PAGE_SIZE = 12;

function MailRow({ mail, active, now, onOpen }: { mail: Schema<"MailItem">; active: boolean; now: number | null; onOpen: () => void }) {
  return (
    <button
      type="button"
      aria-current={active ? "true" : undefined}
      onClick={onOpen}
      className={cn("flex w-full items-start gap-3.5 border-l-3 px-4 py-3.5 text-left transition-colors focus-visible:-outline-offset-2", active ? "border-primary-600 bg-primary-50" : "border-transparent hover:bg-subtle")}
    >
      <span aria-hidden className={cn("mt-0.5 flex size-9 shrink-0 items-center justify-center rounded-full", active ? "bg-primary-600 text-on-primary" : "bg-muted text-ink-muted")}>
        {active ? <MailOpen className="size-4.5" /> : <Mail className="size-4.5" />}
      </span>
      <span className="min-w-0 flex-1">
        <span className="line-clamp-2 text-sm font-semibold">{mail.subject}</span>
        <span className="mt-0.5 block truncate text-13 text-ink-muted">{mail.to_email}</span>
        <span className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-ink-muted">
          <Badge size="sm" tone={mail.kind === "otp" ? "warning" : "primary"}>
            {mailKindLabels[mail.kind]}
          </Badge>
          <time dateTime={mail.created_at}>{now ? formatRecent(mail.created_at, now) : formatDateTime(mail.created_at)}</time>
        </span>
      </span>
    </button>
  );
}

function MailView({ id, onClose }: { id: string; onClose: () => void }) {
  const { data, error, isPending, isFetching, refetch } = useQuery({
    queryKey: ["mailbox", "detail", id],
    queryFn: ({ signal }) => api.get("/dev/mailbox/{mail_id}", { params: { mail_id: id }, signal }),
    staleTime: Infinity,
  });
  return (
    <article className="flex min-w-0 flex-col">
      <Button variant="ghost" className="m-2 w-fit lg:hidden" onClick={onClose}>
        <ArrowLeft aria-hidden />
        Danh sách thư
      </Button>
      {isPending && (
        <LoadingRegion label="Đang mở thư" className="p-6">
          <SkeletonText lines={2} />
          <Skeleton className="mt-6 h-96 rounded-md" />
        </LoadingRegion>
      )}
      {error && <ErrorState error={error} retrying={isFetching} onRetry={() => void refetch()} className="py-20" />}
      {data && (
        <>
          <header className="border-b border-line px-5 pb-4 lg:pt-5">
            <h2 className="text-xl font-semibold">{data.subject}</h2>
            <p className="mt-1 text-13 text-ink-muted">
              Gửi tới <span className="font-medium text-ink">{data.to_email}</span> lúc {formatDateTime(data.created_at)}
            </p>
          </header>
          {/* sandbox: thư không chạy được mã và không đọc được trang; liên kết trong thư mở ở tab mới. */}
          <iframe
            title={`Nội dung thư: ${data.subject}`}
            sandbox="allow-popups allow-popups-to-escape-sandbox"
            srcDoc={`<base target="_blank">${data.html}`}
            className="h-[46rem] w-full rounded-br-lg bg-on-dark"
          />
        </>
      )}
    </article>
  );
}

export function Mailbox() {
  const [params, setParams] = useUrlParams();
  const now = useServerNow();
  const selected = params.get("thu");
  const page = Math.max(1, Math.trunc(Number(params.get("trang"))) || 1);
  const { data, error, isPending, isLoadingError, isFetching, refetch } = useQuery({
    queryKey: ["mailbox", "list", page],
    queryFn: ({ signal }) => api.get("/dev/mailbox", { query: { page, page_size: PAGE_SIZE }, signal }),
    placeholderData: keepPreviousData,
    refetchInterval: (query) => (query.state.error ? false : REFRESH_MS),
  });
  const open = (id: string | null) => setParams({ thu: id });

  if (isLoadingError) {
    // Ngoài APP_ENV=dev, API không có đường dẫn này.
    return isApiError(error) && error.status === 404 ? (
      <EmptyState icon={Inbox} className="rounded-lg border border-line bg-surface py-20" title="Hộp thư demo không bật ở đây" description="Hệ thống gửi thư tới email của bạn. Hãy mở hộp thư đó, xem cả mục Thư rác." />
    ) : (
      <ErrorState error={error} retrying={isFetching} onRetry={() => void refetch()} className="rounded-lg border border-line bg-surface py-20" />
    );
  }
  return (
    <div className="overflow-hidden rounded-lg border border-line bg-surface shadow-sm lg:grid lg:min-h-144 lg:grid-cols-[25rem_minmax(0,1fr)]">
      <section aria-label="Danh sách thư" className={cn("flex flex-col lg:border-r lg:border-line", selected && "max-lg:hidden")}>
        <div className="flex items-center justify-between border-b border-line px-4 py-3">
          <h2 className="font-semibold">Thư đến{data && ` (${data.total})`}</h2>
          <Button variant="ghost" size="icon-sm" aria-label="Làm mới" onClick={() => void refetch()}>
            <RefreshCw aria-hidden className={cn(isFetching && "motion-safe:animate-spin")} />
          </Button>
        </div>
        {isPending && (
          <LoadingRegion label="Đang tải thư" className="flex flex-col gap-3 p-4">
            {[0, 1, 2, 3].map((item) => (
              <Skeleton key={item} className="h-20 rounded-md" />
            ))}
          </LoadingRegion>
        )}
        {data?.items.length === 0 && <EmptyState icon={Inbox} title="Chưa có thư nào" description="Đăng ký tài khoản hoặc đặt lịch, thư sẽ hiện ở đây sau vài giây." />}
        <ul className="divide-y divide-line">
          {data?.items.map((mail) => (
            <li key={mail.id}>
              <MailRow mail={mail} active={mail.id === selected} now={now} onOpen={() => open(mail.id)} />
            </li>
          ))}
        </ul>
        {data && data.total > data.page_size && (
          <Pagination page={data.page} pageSize={data.page_size} total={data.total} unit="thư" className="mt-auto border-t border-line p-4 sm:flex-col" onPageChange={(next) => setParams({ trang: next === 1 ? null : String(next) })} />
        )}
      </section>
      {selected ? (
        <MailView key={selected} id={selected} onClose={() => open(null)} />
      ) : (
        <EmptyState icon={MailOpen} className="hidden justify-center lg:flex" title="Chọn một thư để đọc" description="Mã xác thực, xác nhận lịch hẹn và thư nhắc lịch đều gửi về đây." />
      )}
    </div>
  );
}
