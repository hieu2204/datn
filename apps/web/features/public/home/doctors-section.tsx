import { ArrowRight, CalendarX, Wallet } from "lucide-react";
import Link from "next/link";
import { cache } from "react";
import { serverApi } from "@/lib/api/server";
import type { DoctorCard } from "@/lib/api/types";
import { formatMoney } from "@/lib/format";
import { bookingPath, DoctorFeature, doctorPath } from "@/components/domain/doctor-card";
import { DoctorPhoto } from "@/components/domain/doctor-photo";
import { Rating } from "@/components/domain/rating";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/states";
import { load, type Loaded } from "../data";
import { LoadError } from "../load-error";

const SHOWN = 4;

/** Bác sĩ còn giờ trong 7 ngày tới, điểm cao trước; ưu tiên người có ảnh và mỗi khoa một người. */
export const loadFeaturedDoctors = cache(async (): Promise<Loaded<DoctorCard[]>> => {
  const result = await load(serverApi.get("/doctors", { query: { sort: "rating", page_size: 40 } }));
  if (result.error !== undefined) return result;
  const open = result.data.items.filter((doctor) => doctor.next_slots.length > 0);
  const ranked = [...open.filter((doctor) => doctor.photo_url), ...open.filter((doctor) => !doctor.photo_url)];
  const seen = new Set<string>();
  const distinct = ranked.filter(({ department }) => !seen.has(department.id) && seen.add(department.id));
  return { data: distinct.slice(0, SHOWN) };
});

function DoctorLine({ doctor }: { doctor: DoctorCard }) {
  return (
    <li className="flex items-center gap-4 border-b border-line py-4 first:pt-0 last:border-b-0 last:pb-0 sm:gap-6 lg:py-5">
      <DoctorPhoto name={doctor.display_name} src={doctor.photo_url} sizes="7rem" className="size-22 rounded-16 shadow-xs sm:size-28" />
      <div className="min-w-0 flex-1">
        <p className="text-13 text-ink-muted">{doctor.department.name}</p>
        <h3 className="mt-0.5 text-lg font-semibold">
          <Link href={doctorPath(doctor.id)} className="rounded-sm hover:text-primary-700">
            {doctor.display_name}
          </Link>
        </h3>
        <p className="mt-1 flex items-center gap-1.5 text-sm text-ink-muted">
          <Wallet aria-hidden className="size-4" />
          Phí khám {formatMoney(doctor.fee)}
        </p>
        <Rating value={doctor.rating} count={doctor.review_count} className="mt-1" />
      </div>
      <Button asChild variant="secondary" className="group border-line shadow-xs max-sm:size-11 max-sm:px-0">
        <Link href={bookingPath(doctor.id)} aria-label={`Xem lịch của ${doctor.display_name}`}>
          <span className="hidden sm:inline">Xem lịch</span>
          <ArrowRight aria-hidden className="transition-transform group-hover:translate-x-1" />
        </Link>
      </Button>
    </li>
  );
}

export async function DoctorsThisWeek() {
  const { data, error } = await loadFeaturedDoctors();
  if (error !== undefined) return <LoadError message={error} />;
  const [featured, ...others] = data;
  if (!featured) {
    return <EmptyState icon={CalendarX} title="Tuần này đã kín lịch" description="Bạn có thể xem hồ sơ bác sĩ và chọn ngày khám xa hơn." />;
  }
  return (
    <>
      <div className="grid grid-cols-1 gap-8 lg:grid-cols-[1fr_1fr] lg:gap-10">
        <DoctorFeature doctor={featured} />
        <ul className="flex flex-col justify-between">
          {others.map((doctor) => (
            <DoctorLine key={doctor.id} doctor={doctor} />
          ))}
        </ul>
      </div>
      <p className="mt-6 text-13 text-ink-muted">Lịch và phí khám minh họa. Chọn bác sĩ để xem các ngày còn trống.</p>
    </>
  );
}
