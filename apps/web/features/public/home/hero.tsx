import { Star } from "lucide-react";
import { formatDecimal, formatNumber, addDays, toDateStr } from "@/lib/format";
import { loadDepartments, loadHospital } from "../data";
import { QuickSearch } from "./quick-search";

/** Thẻ tìm lịch cùng dòng số liệu, kéo lên đè một phần ảnh. */
export async function HeroSearch() {
  const [hospital, departments] = await Promise.all([loadHospital(), loadDepartments()]);
  const info = hospital.data;
  const today = info ? toDateStr(info.server_now) : null;
  return (
    <>
      <QuickSearch
        departments={departments.data?.items ?? []}
        dates={info && today ? { today, max: addDays(today, info.policies.book_ahead_days) } : null}
        holdMinutes={info?.policies.hold_minutes ?? null}
      />
      {info && (
        <p className="mt-5 flex flex-wrap items-center justify-center gap-x-5 gap-y-1.5 text-sm text-ink-muted">
          <span className="inline-flex items-center gap-1.5">
            <Star aria-hidden className="size-4 fill-current text-accent-600" />
            <strong className="font-semibold text-ink">{formatDecimal(info.stats.rating)}</strong> từ {formatNumber(info.stats.reviews)} đánh giá
          </span>
          <span>
            <strong className="font-semibold text-ink">{info.stats.doctors}</strong> bác sĩ
          </span>
          <span>
            <strong className="font-semibold text-ink">{info.stats.departments}</strong> chuyên khoa
          </span>
          <span>Dữ liệu minh họa</span>
        </p>
      )}
    </>
  );
}
