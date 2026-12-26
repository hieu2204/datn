"use client";

import { Check, EyeOff, Star } from "lucide-react";
import { keepPreviousData, useMutation, useQueries, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { DoctorAvatar } from "@/components/domain/doctor-card";
import { Stars } from "@/components/domain/rating";
import { criteriaKeys, criteriaLabels } from "@/components/domain/review-item";
import { ReviewStatusBadge } from "@/components/domain/status-badge";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { Pagination } from "@/components/ui/pagination";
import { Progress } from "@/components/ui/progress";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { Tabs } from "@/components/ui/tabs";
import { toast, toastError } from "@/components/ui/toast";
import { api } from "@/lib/api/client";
import type { ReviewStatus, Schema } from "@/lib/api/types";
import { formatDate, formatDateTime } from "@/lib/format";
import { reviewStatusLabels } from "@/lib/labels";
import { ADMIN_KEY } from "./shared";

type AdminReview = Schema<"AdminReview">;

const statuses = ["pending", "approved", "hidden"] as const satisfies readonly ReviewStatus[];
const REVIEWS_KEY = [...ADMIN_KEY, "reviews"];

const emptyTexts: Record<ReviewStatus, { title: string; description: string }> = {
  pending: { title: "Đã duyệt hết", description: "Đánh giá mới của bệnh nhân sẽ chờ ở đây trước khi hiện công khai." },
  approved: { title: "Chưa có đánh giá công khai", description: "Đánh giá được duyệt sẽ hiện trên hồ sơ bác sĩ." },
  hidden: { title: "Không có đánh giá bị ẩn", description: "Đánh giá bị ẩn không hiện công khai và không tính vào điểm của bác sĩ." },
};

export function Reviews() {
  const [status, setStatus] = useState<ReviewStatus>("pending");
  const [page, setPage] = useState(1);
  // Tải cả ba nhóm để số trên tab luôn đúng; chỉ nhóm đang xem đổi trang.
  const queries = useQueries({
    queries: statuses.map((item) => {
      const wanted = item === status ? page : 1;
      return {
        queryKey: [...REVIEWS_KEY, item, wanted],
        queryFn: ({ signal }: { signal: AbortSignal }) => api.get("/admin/reviews", { query: { status: item, page: wanted }, signal }),
        placeholderData: keepPreviousData,
      };
    }),
  });
  const current = queries[statuses.indexOf(status)];

  return (
    <>
      <PageHeader title="Kiểm duyệt đánh giá" icon={Star} tone="teal" description="Chỉ đánh giá đã duyệt mới hiện trên hồ sơ và tính vào điểm của bác sĩ" />
      <Tabs<ReviewStatus>
        aria-label="Trạng thái đánh giá"
        className="mt-4"
        value={status}
        onValueChange={(next) => {
          setStatus(next);
          setPage(1);
        }}
        items={statuses.map((item, index) => ({ value: item, label: reviewStatusLabels[item], count: queries[index]?.data?.total }))}
      >
        {!current || current.isPending ? (
          <LoadingRegion className="flex flex-col gap-4">
            {[0, 1, 2].map((index) => (
              <Skeleton key={index} className="h-44 rounded-lg" />
            ))}
          </LoadingRegion>
        ) : current.isLoadingError || !current.data ? (
          <ErrorState error={current.error} onRetry={() => void current.refetch()} retrying={current.isFetching} className="rounded-16 border border-line bg-surface" />
        ) : current.data.items.length === 0 ? (
          <EmptyState icon={Star} {...emptyTexts[status]} className="rounded-16 border border-line bg-surface" />
        ) : (
          <>
            <ul className="flex flex-col gap-4">
              {current.data.items.map((review) => (
                <li key={review.id}>
                  <ReviewCard review={review} />
                </li>
              ))}
            </ul>
            <Pagination className="mt-5" page={current.data.page} pageSize={current.data.page_size} total={current.data.total} onPageChange={setPage} unit="đánh giá" />
          </>
        )}
      </Tabs>
    </>
  );
}

function ReviewCard({ review }: { review: AdminReview }) {
  const client = useQueryClient();
  const mutation = useMutation({
    mutationFn: (status: "approved" | "hidden") => api.patch("/admin/reviews/{review_id}", { params: { review_id: review.id }, body: { status } }),
    onSuccess: (updated) => {
      toast.success(updated.status === "approved" ? "Đã duyệt, đánh giá hiện trên hồ sơ bác sĩ" : "Đã ẩn đánh giá");
      void client.invalidateQueries({ queryKey: REVIEWS_KEY });
    },
    onError: toastError,
  });
  const working = (status: "approved" | "hidden") => mutation.isPending && mutation.variables === status;
  return (
    <article className="grid grid-cols-1 gap-x-8 gap-y-5 rounded-lg border border-line bg-surface p-5 shadow-xs transition-shadow duration-(--duration-card) ease-out hover:shadow-md lg:grid-cols-[minmax(0,1fr)_15rem] lg:p-6">
      <div className="flex min-w-0 flex-col">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
          <Stars value={review.rating} size="md" />
          <ReviewStatusBadge status={review.status} />
          <span className="text-13 text-ink-muted">Gửi {formatDateTime(review.created_at)}</span>
        </div>
        <p className="mt-3 text-base wrap-break-word">{review.comment || <span className="text-ink-muted">Bệnh nhân chỉ chấm sao, không viết nhận xét.</span>}</p>
        <p className="mt-2 text-13 text-ink-muted">
          {review.author_label} · khám ngày {formatDate(review.visit_date)}
        </p>
        <div className="mt-auto flex flex-wrap items-center justify-between gap-4 pt-5">
          <div className="flex min-w-0 items-center gap-3">
            <DoctorAvatar doctor={review.doctor} size="sm" />
            <p className="min-w-0 text-sm">
              <span className="block truncate font-medium">{review.doctor.display_name}</span>
              <span className="block truncate text-13 text-ink-muted">{review.doctor.department.name}</span>
            </p>
          </div>
          <div className="flex gap-2.5">
            {review.status !== "hidden" && (
              <Button variant="secondary" data-testid="review-hide" loading={working("hidden")} disabled={mutation.isPending} onClick={() => mutation.mutate("hidden")}>
                {!working("hidden") && <EyeOff aria-hidden />}
                Ẩn
              </Button>
            )}
            {review.status !== "approved" && (
              <Button data-testid="review-approve" loading={working("approved")} disabled={mutation.isPending} onClick={() => mutation.mutate("approved")}>
                {!working("approved") && <Check aria-hidden />}
                {review.status === "hidden" ? "Hiện lại" : "Duyệt"}
              </Button>
            )}
          </div>
        </div>
      </div>
      <ul className="flex flex-col justify-center gap-3 rounded-md bg-subtle p-4">
        {criteriaKeys.map((key) => (
          <li key={key} className="text-13">
            <div className="flex justify-between gap-3">
              <span className="text-ink-muted">{criteriaLabels[key]}</span>
              <span className="font-semibold tabular-nums">{review.criteria[key]}/5</span>
            </div>
            <Progress value={review.criteria[key]} max={5} tone="accent" label={criteriaLabels[key]} className="mt-1.5" />
          </li>
        ))}
      </ul>
    </article>
  );
}
