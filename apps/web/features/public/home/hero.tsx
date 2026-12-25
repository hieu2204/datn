import { Calendar, Star } from "lucide-react";
import Image from "next/image";
import { formatDecimal, formatNumber, addDays, toDateStr } from "@/lib/format";
import { cn } from "@/lib/cn";
import { loadDepartments, loadHospital } from "../data";
import motion from "../motion.module.css";
import { QuickSearch } from "./quick-search";

export function Hero() {
  return (
    <section aria-labelledby="hero-title" className="relative isolate overflow-hidden bg-primary-50">
      <div aria-hidden className="absolute inset-y-0 right-0 -z-10 hidden w-[62%] overflow-hidden md:block">
        <Image src="/images/hero/consult.webp" alt="" fill preload quality={85} sizes="62vw" className={cn("object-cover object-[60%_22%] dark:brightness-75", motion.drift)} />
        <div className="absolute inset-0 bg-linear-to-r from-primary-50 via-primary-50/70 via-22% to-transparent to-55%" />
      </div>
      <div className={cn("container-page pt-9 pb-7 md:pt-14 md:pb-44 lg:pt-20 lg:pb-52", motion.enter)}>
        <p className="eyebrow flex items-center gap-2.5 text-ink">
          <Calendar aria-hidden className="size-4.5 text-primary-600" />
          Đặt khám trực tuyến
        </p>
        <h1 id="hero-title" className="mt-4 text-4xl font-bold tracking-tight lg:mt-6 lg:text-6xl">
          Chọn bác sĩ.
          <span className="block text-primary-600">Đặt giờ khám.</span>
        </h1>
        <p className="mt-4 max-w-sm text-ink-muted lg:mt-6 lg:text-lg">Xem phí khám và giờ còn trống trước khi đặt cho bạn hoặc người thân.</p>
      </div>
      <div aria-hidden className="relative h-60 md:hidden">
        <Image src="/images/hero/consult.webp" alt="" fill preload sizes="100vw" className="object-cover object-[70%_25%] dark:brightness-75" />
        <div className="absolute inset-0 bg-linear-to-b from-primary-50 to-transparent to-35%" />
      </div>
    </section>
  );
}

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
