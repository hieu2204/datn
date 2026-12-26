"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { MessageSquareText, Plus, Trash2, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { Fragment } from "react";
import { api } from "@/lib/api/client";
import { getServerNow } from "@/lib/clock";
import { cn } from "@/lib/cn";
import { formatRecent } from "@/lib/format";
import { EMERGENCY_CALLS, HOTLINE, telHref } from "@/lib/site";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/states";
import { CONVERSATIONS_KEY } from "./use-chat";

interface HistoryProps {
  currentId: string | null;
  isGuest: boolean;
  onNew: () => void;
  /** Đóng ngăn kéo trên mobile sau khi chọn. */
  onNavigate?: () => void;
}

/** Danh sách hội thoại: cột trái trên desktop, ngăn kéo trên mobile. */
export function History({ currentId, isGuest, onNew, onNavigate }: HistoryProps) {
  const client = useQueryClient();
  const { data, isPending, error, refetch, isFetching } = useQuery({
    queryKey: CONVERSATIONS_KEY,
    queryFn: ({ signal }) => api.get("/chat/conversations", { signal }),
  });
  const remove = useMutation({
    mutationFn: (id: string) => api.del("/chat/conversations/{conversation_id}", { params: { conversation_id: id } }),
    onSuccess: (_, id) => {
      void client.invalidateQueries({ queryKey: CONVERSATIONS_KEY });
      if (id === currentId) onNew();
    },
  });

  return (
    <div className="flex min-h-full flex-col gap-4 p-4">
      <Button
        variant="secondary"
        fullWidth
        onClick={() => {
          onNew();
          onNavigate?.();
        }}
        data-testid="chat-new"
      >
        <Plus aria-hidden />
        Cuộc trò chuyện mới
      </Button>
      <nav aria-label="Các cuộc trò chuyện" className="min-h-0 flex-1">
        <h2 className="mb-2 px-1 text-sm font-medium text-ink-muted">Gần đây</h2>
        {isPending ? (
          <LoadingRegion label="Đang tải lịch sử" className="flex flex-col gap-2">
            {[0, 1, 2].map((key) => (
              <Skeleton key={key} className="h-15 rounded-md" />
            ))}
          </LoadingRegion>
        ) : !data ? (
          <ErrorState error={error} onRetry={() => void refetch()} retrying={isFetching} className="px-2 py-6" />
        ) : data.items.length === 0 ? (
          <p className="flex flex-col items-center gap-2 rounded-md bg-subtle px-4 py-6 text-center text-13 text-ink-muted">
            <MessageSquareText aria-hidden className="size-6" strokeWidth={1.5} />
            Chưa có cuộc trò chuyện nào.
          </p>
        ) : (
          <ul className="flex flex-col gap-1">
            {data.items.map((item) => {
              const active = item.id === currentId;
              return (
                <li key={item.id} className="group relative">
                  <Link
                    href={`/tro-ly?c=${encodeURIComponent(item.id)}`}
                    aria-current={active ? "page" : undefined}
                    onClick={onNavigate}
                    className={cn("block rounded-md py-2.5 pr-11 pl-3 transition-colors", active ? "bg-primary-50" : "hover:bg-muted")}
                  >
                    <span className={cn("flex items-center gap-1.5 text-sm font-medium", active && "text-primary-700")}>
                      {item.triage_level === "red" && <TriangleAlert aria-label="Có dấu hiệu khẩn cấp" className="size-4 shrink-0 text-danger" />}
                      <span className="truncate">{item.title}</span>
                    </span>
                    <span className="block text-13 text-ink-muted">{formatRecent(item.updated_at, getServerNow() ?? item.updated_at)}</span>
                  </Link>
                  <ConfirmDialog
                    title="Xóa cuộc trò chuyện?"
                    description={`"${item.title}" sẽ bị xóa và không khôi phục được. Lịch hẹn đã đặt không bị ảnh hưởng.`}
                    confirmLabel="Xóa"
                    tone="danger"
                    onConfirm={() => remove.mutateAsync(item.id)}
                    trigger={
                      <Button
                        variant="ghost"
                        size="icon-sm"
                        aria-label={`Xóa cuộc trò chuyện ${item.title}`}
                        className="absolute top-1/2 right-1 -translate-y-1/2 text-ink-muted active:-translate-y-1/2 lg:opacity-0 lg:group-focus-within:opacity-100 lg:group-hover:opacity-100"
                      >
                        <Trash2 aria-hidden />
                      </Button>
                    }
                  />
                </li>
              );
            })}
          </ul>
        )}
        {isGuest && data && data.items.length > 0 && <p className="mt-3 px-1 text-13 text-ink-muted">Bạn chưa đăng nhập: lịch sử chỉ lưu trên trình duyệt này.</p>}
      </nav>
      <div className="rounded-md bg-primary-50 p-4 text-sm">
        <p className="font-semibold">Cần người hỗ trợ?</p>
        <p className="mt-1">
          Gọi{" "}
          <a href={telHref(HOTLINE)} className="touch-target rounded-sm font-medium text-primary-700 hover:underline">
            {HOTLINE}
          </a>
          . Trường hợp khẩn cấp, gọi{" "}
          {EMERGENCY_CALLS.map((number, index) => (
            <Fragment key={number}>
              {index > 0 && " hoặc "}
              <a href={telHref(number)} className="touch-target rounded-sm font-semibold text-danger hover:underline">
                {number}
              </a>
            </Fragment>
          ))}
          .
        </p>
      </div>
    </div>
  );
}
