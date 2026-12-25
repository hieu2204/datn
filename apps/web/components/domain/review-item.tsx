import { Check } from "lucide-react";
import type { ReactNode } from "react";
import { formatDate, formatDecimal } from "@/lib/format";
import type { Criteria, Review } from "@/lib/api/types";
import { Badge } from "@/components/ui/badge";
import { Stars } from "./rating";

export const criteriaLabels: Record<keyof Criteria, string> = {
  chuyen_mon: "Chuyên môn",
  thai_do: "Thái độ",
  giai_thich: "Giải thích dễ hiểu",
  thoi_gian_cho: "Thời gian chờ",
};

export const criteriaKeys = Object.keys(criteriaLabels) as (keyof Criteria)[];

export function ReviewItem({ review, actions }: { review: Review; actions?: ReactNode }) {
  return (
    <article className="border-t border-line py-4 first:border-t-0">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5 text-sm">
        <Stars value={review.rating} />
        <span className="font-semibold">{review.author_label}</span>
        <Badge tone="success" size="sm">
          <Check aria-hidden />
          Đã khám tại An Tâm
        </Badge>
        <time dateTime={review.visit_date} className="text-13 text-ink-muted">
          {formatDate(review.visit_date)}
        </time>
      </div>
      {review.comment && <p className="mt-2 text-sm wrap-break-word">{review.comment}</p>}
      {actions && <div className="mt-3 flex gap-2">{actions}</div>}
    </article>
  );
}

/** Điểm trung bình bốn tiêu chí. */
export function CriteriaScores({ criteria }: { criteria: Criteria }) {
  return (
    <dl className="flex flex-wrap gap-3">
      {criteriaKeys.map((key) => (
        <div key={key} className="flex flex-col-reverse rounded-md bg-subtle px-4 py-3">
          <dt className="text-13 text-ink-muted">{criteriaLabels[key]}</dt>
          <dd className="font-semibold">{formatDecimal(criteria[key])}</dd>
        </div>
      ))}
    </dl>
  );
}
