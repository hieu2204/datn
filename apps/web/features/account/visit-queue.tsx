"use client";

import { useQuery } from "@tanstack/react-query";
import { UsersRound } from "lucide-react";
import { useEffect } from "react";
import { api } from "@/lib/api/client";
import { APPOINTMENTS_KEY, useRefreshAppointments } from "./queries";

const REFRESH_MS = 30_000;
// Lưới giờ khám cố định 15 phút (CSDL ràng buộc).
const SLOT_MINUTES = 15;

/** Số người đợi trước. Chỉ hỏi lại khi tab đang hiện (mặc định của TanStack Query). */
export function VisitQueue({ code }: { code: string }) {
  const refresh = useRefreshAppointments();
  const { data, isError } = useQuery({
    queryKey: [...APPOINTMENTS_KEY, "queue", code],
    queryFn: ({ signal }) => api.get("/appointments/{code}/queue", { params: { code }, signal }),
    refetchInterval: REFRESH_MS,
    staleTime: 0,
  });
  const moved = data !== undefined && data.status !== "checked_in";
  useEffect(() => {
    // Bác sĩ đã gọi vào khám: tải lại lịch để cả trang đổi theo.
    if (moved) void refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `refresh` là hàm mới mỗi lần vẽ
  }, [moved]);

  const ahead = moved ? null : (data?.ahead ?? null);
  return (
    <section aria-label="Lượt khám của bạn" className="mt-4 flex items-start gap-4 rounded-lg border border-primary-200 bg-primary-50 p-5" data-testid="visit-queue">
      <span aria-hidden className="flex size-12 shrink-0 items-center justify-center rounded-md bg-surface text-primary-600 shadow-xs">
        <UsersRound className="size-6" />
      </span>
      <div className="min-w-0">
        {/* Vùng đọc chỉ chứa câu này, nên trình đọc màn hình chỉ nói khi con số thật sự đổi. */}
        <p role="status" className="text-xl font-bold text-primary-700">
          {ahead === null ? "Bạn đã check-in" : ahead === 0 ? "Sắp tới lượt bạn" : `Còn ${ahead} người trước bạn`}
        </p>
        {ahead ? <p className="mt-1 text-sm font-semibold">Dự kiến chờ khoảng {ahead * SLOT_MINUTES} phút. Ca khám có thể nhanh hoặc lâu hơn.</p> : null}
        <p className="mt-1 text-sm">Hãy ngồi chờ{data ? ` ở ${data.room}` : ""}, nhân viên sẽ gọi tên bạn.</p>
        <p className="mt-1 text-sm text-ink-muted">{isError ? "Chưa cập nhật được số người chờ. Hệ thống sẽ tự thử lại." : "Số này tự cập nhật. Có thể tăng khi người hẹn sớm hơn bạn đến nơi."}</p>
      </div>
    </section>
  );
}
