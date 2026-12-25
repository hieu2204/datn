import { Check, MapPin, Star } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import { formatDecimal, formatMoney, formatNumber, formatWeekdayNumber } from "@/lib/format";
import { sessionLabels } from "@/lib/labels";
import type { DoctorDetail, Session } from "@/lib/api/types";
import { serverApi } from "@/lib/api/server";
import { DoctorAvatar, doctorPath } from "@/components/domain/doctor-card";
import { DoctorPhoto } from "@/components/domain/doctor-photo";
import { RatingDistribution, Stars } from "@/components/domain/rating";
import { CriteriaScores, ReviewItem } from "@/components/domain/review-item";
import { Breadcrumb } from "@/components/ui/breadcrumb";
import { load } from "../data";
import { LoadError } from "../load-error";
import { ArrowLink } from "../section";

export function ProfileHero({ doctor }: { doctor: DoctorDetail }) {
  const facts = [
    { value: `${doctor.years_experience} năm`, label: "kinh nghiệm" },
    { value: formatMoney(doctor.fee), label: "phí khám" },
    { value: doctor.accepts_bhyt ? "Có" : "Không", label: "nhận BHYT" },
  ];
  return (
    <section className="relative isolate overflow-hidden bg-primary-50 lg:rounded-br-[4.5rem]">
      <div aria-hidden className="absolute -top-24 -right-24 -z-10 size-96 rounded-full bg-primary-100/60" />
      <div aria-hidden className="absolute right-56 -bottom-40 -z-10 size-72 rounded-full bg-teal-100/50" />
      <div className="container-page py-7 lg:py-10">
        <Breadcrumb
          items={[
            { label: "Trang chủ", href: "/" },
            { label: "Bác sĩ", href: "/bac-si" },
            { label: `Khoa ${doctor.department.name}`, href: `/chuyen-khoa/${doctor.department.id}` },
            { label: doctor.display_name },
          ]}
        />
        <div className="mt-5 flex flex-col gap-6 sm:flex-row sm:items-center lg:gap-10">
          <DoctorPhoto name={doctor.display_name} src={doctor.photo_url} priority sizes="(min-width: 1024px) 14rem, 10rem" className="size-40 rounded-lg shadow-md ring-4 ring-surface lg:h-64 lg:w-56" />
          <div className="min-w-0 flex-1">
            <p className="eyebrow flex items-center gap-1.5 text-primary-700">
              <MapPin aria-hidden className="size-4" />
              Khoa {doctor.department.name} · {doctor.room}
            </p>
            <h1 className="mt-2 text-3xl font-bold lg:text-5xl">{doctor.display_name}</h1>
            <p className="mt-2 text-ink-muted">{doctor.position}</p>
            <ul aria-label="Chuyên sâu" className="mt-4 flex flex-wrap gap-2">
              {doctor.focus.map((item) => (
                <li key={item} className="rounded-full border border-line bg-surface px-3.5 py-1.5 text-sm font-medium shadow-xs">
                  {item}
                </li>
              ))}
            </ul>
            {doctor.review_count > 0 && (
              <p className="mt-4 flex items-center gap-3 text-sm text-ink-muted">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-accent-50 px-3 py-1 font-semibold text-accent-700">
                  <Star aria-hidden className="size-4 fill-current" />
                  {formatDecimal(doctor.rating)}
                </span>
                {formatNumber(doctor.review_count)} đánh giá
              </p>
            )}
          </div>
          <dl className="grid grid-cols-3 gap-2.5 sm:max-lg:hidden lg:flex lg:gap-3">
            {facts.map(({ value, label }) => (
              <div key={label} className="flex flex-col-reverse justify-end rounded-16 bg-surface px-3 py-4 text-center shadow-sm lg:min-w-28 lg:px-5">
                <dt className="text-13 text-ink-muted">{label}</dt>
                <dd className="font-semibold whitespace-nowrap lg:text-lg">{value}</dd>
              </div>
            ))}
          </dl>
        </div>
      </div>
    </section>
  );
}

function Block({ id, title, action, children }: { id?: string; title: string; action?: ReactNode; children: ReactNode }) {
  return (
    <section id={id} className="scroll-mt-36 rounded-lg border border-line bg-surface p-5 shadow-xs lg:p-7">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xl font-semibold">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}

const SESSIONS: Session[] = ["morning", "afternoon"];

function ShiftTable({ shifts }: { shifts: DoctorDetail["shifts"] }) {
  const has = (weekday: number, session: Session) => shifts.some((shift) => shift.weekday === weekday && shift.session === session);
  return (
    <div className="relative">
      <table className="w-full table-fixed border-separate border-spacing-1 sm:border-spacing-1.5 text-center text-sm">
        <caption className="sr-only">Ca khám cố định trong tuần</caption>
        <thead>
          <tr>
            <td className="w-12 sm:w-16" />
            {[1, 2, 3, 4, 5, 6, 7].map((weekday) => (
              <th key={weekday} scope="col" className="pb-1 font-medium text-ink-muted">
                <abbr title={formatWeekdayNumber(weekday)} className="no-underline">
                  {formatWeekdayNumber(weekday, "short")}
                </abbr>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {SESSIONS.map((session) => (
            <tr key={session}>
              <th scope="row" className="text-left font-medium text-ink-muted">
                {sessionLabels[session]}
              </th>
              {[1, 2, 3, 4, 5, 6, 7].map((weekday) => {
                const works = has(weekday, session);
                return (
                  <td key={weekday} className={cn("h-11 rounded-8", works ? "bg-primary-50 text-primary-700" : "bg-subtle text-ink-muted")}>
                    {works ? <Check aria-hidden className="mx-auto size-4.5" strokeWidth={2.5} /> : <span aria-hidden>–</span>}
                    <span className="sr-only">{works ? "Có khám" : "Không khám"}</span>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function RatingSummary({ doctor }: { doctor: DoctorDetail }) {
  return (
    <>
      <div className="grid grid-cols-1 items-center gap-6 sm:grid-cols-[auto_1fr] sm:gap-10">
        <div className="flex items-center gap-4 sm:flex-col sm:gap-1.5">
          <p className="text-5xl font-bold tabular-nums">{formatDecimal(doctor.rating)}</p>
          <div className="flex flex-col gap-1 sm:items-center">
            <Stars value={doctor.rating} />
            <p className="text-13 text-ink-muted">{formatNumber(doctor.review_count)} đánh giá</p>
          </div>
        </div>
        <RatingDistribution distribution={doctor.rating_distribution} />
      </div>
      {doctor.criteria_avg && (
        <div className="mt-6">
          <CriteriaScores criteria={doctor.criteria_avg} />
        </div>
      )}
    </>
  );
}

/** Ba đánh giá mới nhất; danh sách đủ nằm ở /danh-gia. */
export async function LatestReviews({ doctor }: { doctor: DoctorDetail }) {
  const { data, error } = await load(serverApi.get("/doctors/{doctor_id}/reviews", { params: { doctor_id: doctor.id }, query: { page_size: 3 } }));
  if (error !== undefined) return <LoadError message={error} className="py-8" />;
  return (
    <div className="mt-6 border-t border-line pt-2">
      {data.items.map((review) => (
        <ReviewItem key={review.id} review={review} />
      ))}
    </div>
  );
}

export function ProfileDetails({ doctor, reviews }: { doctor: DoctorDetail; reviews: ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-5">
      <Block id="gioi-thieu" title="Giới thiệu">
        <p className="text-ink-muted">{doctor.bio}</p>
        {doctor.focus.length > 0 && (
          <>
            <h3 className="mt-6 mb-3 font-semibold">Chuyên môn</h3>
            <ul className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              {doctor.focus.map((item) => (
                <li key={item} className="flex items-center gap-2.5 text-sm">
                  <span aria-hidden className="flex size-6 items-center justify-center rounded-full bg-teal-50 text-teal-700">
                    <Check className="size-3.5" strokeWidth={3} />
                  </span>
                  {item}
                </li>
              ))}
            </ul>
          </>
        )}
      </Block>
      <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
        <Block title="Quá trình công tác">
          <ol className="flex flex-col">
            {doctor.career.toSorted((a, b) => b.from - a.from).map((item) => (
              <li key={`${item.from}-${item.title}`} className="relative flex gap-4 pb-5 last:pb-0 not-last:before:absolute not-last:before:top-4 not-last:before:bottom-0 not-last:before:left-[5px] not-last:before:w-px not-last:before:bg-primary-200">
                <span aria-hidden className="mt-1.5 size-2.75 shrink-0 rounded-full bg-primary-600 ring-4 ring-primary-50" />
                <span className="text-sm">
                  <span className="block font-semibold tabular-nums">
                    {item.from} – {item.to ?? "nay"}
                  </span>
                  <span className="text-ink-muted">{item.title}</span>
                </span>
              </li>
            ))}
          </ol>
        </Block>
        <Block title="Học vấn">
          <ul className="flex flex-col gap-4 text-sm">
            {doctor.education.toSorted((a, b) => b.year - a.year).map((item) => (
              <li key={`${item.year}-${item.degree}`} className="flex gap-4">
                <span className="h-fit rounded-8 bg-primary-50 px-2.5 py-1 font-semibold text-primary-700 tabular-nums">{item.year}</span>
                <span>
                  <span className="block font-medium">{item.degree}</span>
                  <span className="text-ink-muted">{item.school}</span>
                </span>
              </li>
            ))}
          </ul>
        </Block>
      </div>
      <Block id="lich-lam-viec" title="Lịch làm việc">
        <ShiftTable shifts={doctor.shifts} />
        <p className="mt-3 text-13 text-ink-muted">Lịch cố định hằng tuần. Ngày nghỉ, ngày lễ và giờ còn trống xem ở phần đặt lịch.</p>
      </Block>
      <Block
        id="danh-gia"
        title="Đánh giá từ người bệnh"
        action={doctor.review_count > 0 && <ArrowLink href={`${doctorPath(doctor.id)}/danh-gia`}>Xem tất cả</ArrowLink>}
      >
        {doctor.review_count > 0 ? (
          <>
            <RatingSummary doctor={doctor} />
            {reviews}
          </>
        ) : (
          <p className="text-sm text-ink-muted">Bác sĩ chưa có đánh giá nào.</p>
        )}
        <p className="mt-4 text-13 text-ink-muted">Chỉ người đã khám xong tại An Tâm mới được đánh giá. Nội dung đánh giá là dữ liệu minh họa.</p>
      </Block>
      {doctor.same_department.length > 0 && (
        <Block title={`Bác sĩ cùng khoa ${doctor.department.name}`}>
          <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {doctor.same_department.map((other) => (
              <li key={other.id}>
                <Link href={doctorPath(other.id)} className="group flex h-full items-center gap-3.5 rounded-16 bg-subtle p-3.5 transition-[background-color,box-shadow] hover:bg-primary-50 hover:shadow-sm">
                  <DoctorAvatar doctor={other} size="md" className="size-14" />
                  <span className="min-w-0">
                    <span className="block text-sm font-semibold group-hover:text-primary-700">{other.display_name}</span>
                    <span className="block text-13 text-ink-muted">Phí khám {formatMoney(other.fee)}</span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </Block>
      )}
    </div>
  );
}
