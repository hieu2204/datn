import { TriangleAlert } from "lucide-react";
import { EMERGENCY_NUMBER, HOTLINE, HOTLINE_HOURS, telHref } from "@/lib/site";

/** Thanh cấp cứu trên cùng mọi trang công khai. */
export function EmergencyBar() {
  return (
    <div role="region" aria-label="Thông tin cấp cứu" className="bg-danger-bg text-13 text-ink">
      <p className="container-page flex min-h-9 flex-wrap items-center justify-center gap-x-1.5 py-1.5 text-center">
        <TriangleAlert aria-hidden className="size-4 shrink-0 text-danger" />
        <span>
          Cấp cứu<span className="hidden sm:inline"> hoặc dấu hiệu nguy hiểm</span>: gọi
        </span>
        <a href={telHref(EMERGENCY_NUMBER)} className="touch-target rounded-sm px-1 font-bold text-danger hover:underline">
          {EMERGENCY_NUMBER}
        </a>
        <span aria-hidden>·</span>
        <span>
          Hotline<span className="hidden sm:inline"> đặt lịch</span>{" "}
          <a href={telHref(HOTLINE)} className="touch-target rounded-sm hover:underline">
            {HOTLINE}
          </a>
          <span className="hidden sm:inline"> ({HOTLINE_HOURS})</span>
        </span>
      </p>
    </div>
  );
}
