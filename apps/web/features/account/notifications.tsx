"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Bell, CalendarCheck, CalendarClock, CalendarSync, CalendarX, CheckCheck, Clock, FileText, ReceiptText, Star, UserCheck, type LucideIcon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useRef } from "react";
import { api } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { useServerNow } from "@/lib/clock";
import { formatDateTime, formatRecent } from "@/lib/format";
import type { Notification } from "@/lib/api/types";
import { useStayInPages, useUrlParams } from "@/features/public/use-url-params";
import { ME_KEY, safeNextPath } from "@/lib/session";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { Pagination } from "@/components/ui/pagination";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { toastError } from "@/components/ui/toast";
import { NOTIFICATIONS_KEY, useNotifications } from "./queries";

const looks: Record<string, { icon: LucideIcon; tile: string }> = {
  booking_confirmed: { icon: CalendarCheck, tile: "bg-success-bg text-success" },
  booking_rescheduled: { icon: CalendarClock, tile: "bg-primary-50 text-primary-600" },
  booking_cancelled: { icon: CalendarX, tile: "bg-danger-bg text-danger" },
  booking_affected: { icon: CalendarSync, tile: "bg-warning-bg text-warning" },
  booking_restored: { icon: CalendarCheck, tile: "bg-success-bg text-success" },
  remind_24h: { icon: Clock, tile: "bg-warning-bg text-warning" },
  remind_2h: { icon: Clock, tile: "bg-warning-bg text-warning" },
  review: { icon: Star, tile: "bg-accent-50 text-accent-600" },
  payment: { icon: ReceiptText, tile: "bg-success-bg text-success" },
  visit_result: { icon: FileText, tile: "bg-primary-50 text-primary-600" },
  earlier_slot: { icon: Clock, tile: "bg-primary-50 text-primary-600" },
  profile_linked: { icon: UserCheck, tile: "bg-success-bg text-success" },
};
const defaultLook = { icon: Bell, tile: "bg-muted text-ink-muted" };

/** Đánh dấu đã đọc; không truyền id nghĩa là tất cả. */
export function useMarkRead() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (ids?: string[]) => api.post("/notifications/read", { body: ids ? { ids } : {} }),
    onSuccess: () => Promise.all([client.invalidateQueries({ queryKey: NOTIFICATIONS_KEY }), client.invalidateQueries({ queryKey: ME_KEY })]),
  });
}

export function NotificationRow({ item, now, compact = false }: { item: Notification; now: number | null; compact?: boolean }) {
  const router = useRouter();
  const markRead = useMarkRead();
  const { icon: Icon, tile } = looks[item.kind] ?? defaultLook;

  function open() {
    if (!item.read) markRead.mutate([item.id]);
    if (item.link) router.push(safeNextPath(item.link, "/tai-khoan/thong-bao"));
  }

  return (
    <button type="button" onClick={open} className={cn("flex w-full items-start gap-4 text-left transition-colors hover:bg-subtle focus-visible:-outline-offset-2", compact ? "px-5 py-3.5 lg:px-6" : "px-4 py-4.5 sm:px-6", !item.read && "bg-primary-50/60")}>
      <span aria-hidden className={cn("flex size-10 shrink-0 items-center justify-center rounded-md", tile)}>
        <Icon className="size-5" />
      </span>
      <span className="min-w-0 flex-1">
        <span className={cn("block text-sm", item.read ? "font-medium" : "font-semibold")}>{item.title}</span>
        <span className={cn("mt-0.5 block text-sm text-ink-muted", compact && "line-clamp-1")}>{item.body}</span>
        <time dateTime={item.created_at} className="mt-1 block text-13 text-ink-muted">
          {now ? formatRecent(item.created_at, now) : formatDateTime(item.created_at)}
        </time>
      </span>
      {!item.read && (
        <span className="mt-1.5 size-2.5 shrink-0 rounded-full bg-primary-600">
          <span className="sr-only">Chưa đọc</span>
        </span>
      )}
    </button>
  );
}

export function NotificationCenter() {
  const [params, setParams] = useUrlParams();
  const top = useRef<HTMLDivElement>(null);
  const now = useServerNow();
  const page = Math.max(1, Math.trunc(Number(params.get("trang"))) || 1);
  const { data, error, isPending, isPlaceholderData, isLoadingError, isFetching, refetch } = useNotifications(page);
  useStayInPages(isPlaceholderData ? undefined : data, setParams);
  const markRead = useMarkRead();
  return (
    <div ref={top} className="scroll-mt-24">
      <PageHeader
        title="Thông báo"
        icon={Bell}
        description={data && (data.unread > 0 ? `${data.unread} thông báo chưa đọc` : "Bạn đã đọc hết thông báo")}
        actions={
          <Button variant="secondary" loading={markRead.isPending} disabled={!data || data.unread === 0} onClick={() => markRead.mutate(undefined, { onError: toastError })}>
            {!markRead.isPending && <CheckCheck aria-hidden />}
            Đánh dấu đã đọc hết
          </Button>
        }
      />
      <div className={cn("mt-6 overflow-hidden rounded-lg border border-line bg-surface shadow-xs transition-opacity", isPlaceholderData && "opacity-60")}>
        {isPending && (
          <LoadingRegion label="Đang tải thông báo" className="flex flex-col gap-4 p-5">
            {[0, 1, 2, 3].map((item) => (
              <Skeleton key={item} className="h-16 rounded-md" />
            ))}
          </LoadingRegion>
        )}
        {isLoadingError && <ErrorState error={error} retrying={isFetching} onRetry={() => void refetch()} />}
        {data?.items.length === 0 && <EmptyState icon={Bell} title="Chưa có thông báo" description="Xác nhận lịch hẹn, nhắc lịch và thay đổi sẽ hiện ở đây." />}
        <ul className="divide-y divide-line">
          {data?.items.map((item) => (
            <li key={item.id}>
              <NotificationRow item={item} now={now} />
            </li>
          ))}
        </ul>
      </div>
      {data && data.total > data.page_size && (
        <Pagination
          page={data.page}
          pageSize={data.page_size}
          total={data.total}
          unit="thông báo"
          className="mt-6"
          onPageChange={(next) => {
            setParams({ trang: next === 1 ? null : String(next) });
            top.current?.scrollIntoView();
          }}
        />
      )}
    </div>
  );
}
