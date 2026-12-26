import { ArrowRight, ChevronRight, MapPin, Shield, Wallet } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import { formatDayMonth, formatMoney, formatTime, toDateStr } from "@/lib/format";
import type { DoctorBrief, DoctorCard as DoctorCardData, SlotRef } from "@/lib/api/types";
import { Avatar, type AvatarSize } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { DoctorPhoto } from "./doctor-photo";
import { Price } from "./price";
import { Rating } from "./rating";
import { SlotChips } from "./slot-grid";

export const doctorPath = (id: string) => `/bac-si/${id}`;

/** Đường dẫn bước 2 đặt lịch, chọn sẵn bác sĩ và (nếu có) giờ. */
export function bookingPath(doctorId: string, startsAt?: string): string {
  const base = `/dat-lich?buoc=2&bac-si=${doctorId}`;
  return startsAt ? `${base}&ngay=${toDateStr(startsAt)}&gio=${formatTime(startsAt)}` : base;
}

export function DoctorAvatar({ doctor, size = "lg", className }: { doctor: Pick<DoctorBrief, "display_name" | "photo_url">; size?: AvatarSize; className?: string }) {
  return <Avatar name={doctor.display_name} src={doctor.photo_url} size={size} tone="primary" className={className} />;
}

interface DoctorCardProps {
  doctor: DoctorCardData;
  /** Thay liên kết đặt lịch bằng hành động tại chỗ (bước 1 đặt lịch, thẻ chat). */
  onSelect?: (doctor: DoctorCardData, slot?: SlotRef) => void;
  selectLabel?: string;
  /** Cấp thẻ tiêu đề cho đúng dàn ý của trang. */
  as?: "h2" | "h3";
}

/** Thẻ bác sĩ trong danh sách tìm kiếm: thông tin bên trái, giờ trống và nút bên phải. */
export function DoctorCard({ doctor, onSelect, selectLabel = "Đặt lịch", as: Heading = "h3" }: DoctorCardProps) {
  const facts = [`${doctor.years_experience} năm kinh nghiệm`, `Khoa ${doctor.department.name}`];
  return (
    <article className="flex flex-col gap-5 rounded-md border border-line bg-surface p-5 shadow-xs transition-[border-color,box-shadow] duration-(--duration-card) ease-out hover:border-primary-200 hover:shadow-md md:flex-row md:p-6">
      <div className="flex min-w-0 flex-1 items-start gap-4 md:gap-5">
        <DoctorAvatar doctor={doctor} />
        <div className="min-w-0 flex-1">
          <Heading className="text-lg font-semibold">
            <Link href={doctorPath(doctor.id)} className="rounded-sm hover:text-primary-700">
              {doctor.display_name}
            </Link>
          </Heading>
          <Rating value={doctor.rating} count={doctor.review_count} className="mt-1" />
          <p className="mt-1.5 text-sm text-ink-muted">{facts.join(" · ")}</p>
          {doctor.focus.length > 0 && <p className="mt-1 text-sm">Chuyên sâu: {doctor.focus.join(", ")}</p>}
          <p className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-13 text-ink-muted">
            <span className="flex items-center gap-1.5">
              <MapPin aria-hidden className="size-4" />
              {doctor.room}
            </span>
            {doctor.accepts_bhyt && (
              <span className="flex items-center gap-1.5">
                <Shield aria-hidden className="size-4" />
                Nhận BHYT
              </span>
            )}
          </p>
        </div>
      </div>
      <div className="flex flex-col gap-3 border-t border-line pt-4 md:w-[22.5rem] md:shrink-0 md:border-t-0 md:pt-0">
        <div className="flex items-baseline justify-between gap-3">
          <p className="text-sm text-ink-muted">{doctor.next_slots_date ? `Giờ trống ${formatDayMonth(doctor.next_slots_date)}` : "Giờ trống"}</p>
          <Price value={doctor.fee} className="text-sm" />
        </div>
        <SlotChips
          slots={doctor.next_slots}
          empty="Chưa có giờ trống trong 7 ngày tới"
          {...(onSelect ? { onSelect: (slot) => onSelect(doctor, slot) } : { hrefFor: (slot) => bookingPath(doctor.id, slot.starts_at) })}
        />
        <div className="mt-auto grid grid-cols-2 gap-2.5">
          <Button variant="secondary" asChild>
            <Link href={doctorPath(doctor.id)}>Xem hồ sơ</Link>
          </Button>
          {onSelect ? (
            <Button onClick={() => onSelect(doctor)}>{selectLabel}</Button>
          ) : (
            <Button asChild>
              <Link href={bookingPath(doctor.id)}>{selectLabel}</Link>
            </Button>
          )}
        </div>
      </div>
    </article>
  );
}

/** Thẻ lớn có ảnh chân dung ở trang chủ. */
export function DoctorFeature({ doctor }: { doctor: DoctorCardData }) {
  return (
    <article className="flex h-full flex-col overflow-hidden rounded-lg border border-line bg-surface shadow-xs">
      <div className="flex flex-1 flex-col sm:flex-row">
        <DoctorPhoto name={doctor.display_name} src={doctor.photo_url} className="aspect-4/3 w-full rounded-br-2xl sm:aspect-auto sm:min-h-85 sm:w-[44%]" sizes="(min-width: 640px) 20rem, 100vw" />
        <div className="flex flex-1 flex-col p-6">
          <p className="eyebrow">{doctor.department.name}</p>
          <h3 className="mt-3 text-2xl font-semibold">{doctor.display_name}</h3>
          <p className="mt-3 text-sm text-ink-muted">{doctor.years_experience} năm kinh nghiệm</p>
          <p className="mt-1.5 flex items-center gap-1.5 text-sm text-ink-muted">
            <MapPin aria-hidden className="size-4" />
            {doctor.room}
          </p>
          <p className="mt-6 text-13 text-ink-muted">Phí khám</p>
          <Price value={doctor.fee} className="text-2xl" />
          <Link href={doctorPath(doctor.id)} className="group mt-5 inline-flex w-fit items-center gap-1.5 rounded-sm text-sm font-semibold hover:text-primary-700">
            Xem hồ sơ bác sĩ
            <ArrowRight aria-hidden className="size-4 transition-transform duration-(--duration-card) ease-out group-hover:translate-x-1" />
          </Link>
        </div>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line px-6 py-4">
        <p className="text-sm font-semibold">{doctor.next_slots_date ? `Giờ trống ${formatDayMonth(doctor.next_slots_date)}` : "Giờ trống"}</p>
        <SlotChips slots={doctor.next_slots.slice(0, 3)} tone="soft" hrefFor={(slot) => bookingPath(doctor.id, slot.starts_at)} />
      </div>
    </article>
  );
}

/** Dòng bác sĩ gọn: danh sách trang chủ, bác sĩ cùng khoa, mobile. */
export function DoctorRow({ doctor, meta, href = doctorPath(doctor.id), className }: { doctor: DoctorBrief; meta?: ReactNode; href?: string; className?: string }) {
  return (
    <Link
      href={href}
      className={cn(
        "group flex items-center gap-4 rounded-lg border border-line bg-surface p-4 shadow-xs transition-[border-color,box-shadow] duration-(--duration-card) ease-out hover:border-primary-200 hover:shadow-md",
        className,
      )}
    >
      <DoctorAvatar doctor={doctor} size="md" />
      <span className="min-w-0 flex-1">
        <span className="block font-semibold text-ink group-hover:text-primary-700">{doctor.display_name}</span>
        <span className="block text-13 text-ink-muted">{meta ?? `${doctor.department.name} · ${formatMoney(doctor.fee)}`}</span>
      </span>
      <ChevronRight aria-hidden className="size-5 shrink-0 text-ink-muted transition-transform duration-(--duration-card) ease-out group-hover:translate-x-0.5" />
    </Link>
  );
}

/** Khối bác sĩ nền xanh nhạt ở đầu bước chọn giờ. */
export function DoctorBanner({ doctor, yearsExperience }: { doctor: DoctorBrief; yearsExperience?: number }) {
  const facts = [`Khoa ${doctor.department.name}`, yearsExperience && `${yearsExperience} năm kinh nghiệm`, doctor.room].filter(Boolean);
  return (
    <div className="flex items-center gap-4 rounded-md bg-primary-50 p-4 sm:gap-5 sm:p-5">
      <DoctorAvatar doctor={doctor} className="max-sm:size-14" />
      <div className="min-w-0">
        <p className="text-xl font-semibold">{doctor.display_name}</p>
        <p className="mt-1 flex items-start gap-2 text-sm text-ink-muted">
          <MapPin aria-hidden className="mt-0.5 size-4 shrink-0" />
          {facts.join(" · ")}
        </p>
        <p className="mt-1 flex items-start gap-2 text-sm font-medium">
          <Wallet aria-hidden className="mt-0.5 size-4 shrink-0" />
          Phí khám {formatMoney(doctor.fee)} · Thanh toán tại quầy
        </p>
      </div>
    </div>
  );
}
