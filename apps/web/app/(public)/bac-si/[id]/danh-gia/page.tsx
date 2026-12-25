import { MessageSquareText, Star } from "lucide-react";
import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { DoctorRow } from "@/components/domain/doctor-card";
import { ReviewItem } from "@/components/domain/review-item";
import { PageHero } from "@/components/layout/page-header";
import { Pagination } from "@/components/ui/pagination";
import { EmptyState } from "@/components/ui/states";
import { TabLinks } from "@/components/ui/tabs";
import { load, loadDoctor } from "@/features/public/data";
import { RatingSummary } from "@/features/public/doctors/doctor-profile";
import { LoadError } from "@/features/public/load-error";
import { lastPageIfPast } from "@/features/public/pages";
import { serverApi } from "@/lib/api/server";

export const dynamic = "force-dynamic";

interface Props {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ sao?: string | string[]; trang?: string | string[] }>;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { data } = await loadDoctor((await params).id);
  return { title: data ? `Đánh giá ${data.display_name}` : "Đánh giá bác sĩ" };
}

/** Số nguyên trong khoảng cho phép, giá trị khác trên URL bị bỏ qua. */
function wholeNumber(value: string | string[] | undefined, max: number): number | undefined {
  const parsed = Number(value);
  return Number.isInteger(parsed) && parsed >= 1 && parsed <= max ? parsed : undefined;
}

export default async function DoctorReviewsPage({ params, searchParams }: Props) {
  const { id } = await params;
  const { sao, trang } = await searchParams;
  const rating = wholeNumber(sao, 5);
  const page = wholeNumber(trang, 1000) ?? 1;
  const [{ data: doctor, error }, reviews] = await Promise.all([
    loadDoctor(id),
    load(serverApi.get("/doctors/{doctor_id}/reviews", { params: { doctor_id: id }, query: { rating, page, page_size: 10 } })),
  ]);
  if (error !== undefined) return <LoadError message={error} className="py-24" />;

  const base = `/bac-si/${doctor.id}/danh-gia`;
  const hrefFor = (star: number | undefined, target = 1) => {
    const query = new URLSearchParams({ ...(star && { sao: String(star) }), ...(target > 1 && { trang: String(target) }) });
    return query.size ? `${base}?${query}` : base;
  };
  const lastPage = reviews.data && lastPageIfPast(reviews.data);
  if (lastPage) redirect(hrefFor(rating, lastPage));
  return (
    <>
      <PageHero
        title={`Đánh giá ${doctor.display_name}`}
        icon={Star}
        breadcrumb={[
          { label: "Trang chủ", href: "/" },
          { label: "Bác sĩ", href: "/bac-si" },
          { label: doctor.display_name, href: `/bac-si/${doctor.id}` },
          { label: "Đánh giá" },
        ]}
        description="Chỉ người đã khám xong tại An Tâm mới được đánh giá. Nội dung là dữ liệu minh họa."
      />
      <div className="container-page grid grid-cols-1 items-start gap-6 py-8 lg:grid-cols-[25rem_minmax(0,1fr)] lg:py-10">
        <div className="flex flex-col gap-4 lg:sticky lg:top-24">
          <DoctorRow doctor={doctor} />
          {doctor.review_count > 0 && (
            <section aria-label="Tổng hợp đánh giá" className="rounded-lg border border-line bg-surface p-5 shadow-sm lg:p-6 [&>div:first-child]:sm:grid-cols-1">
              <RatingSummary doctor={doctor} />
            </section>
          )}
        </div>
        <section aria-label="Danh sách đánh giá" className="rounded-lg border border-line bg-surface p-5 shadow-xs lg:p-7">
          <TabLinks
            appearance="pill"
            aria-label="Lọc theo số sao"
            current={hrefFor(rating)}
            items={[
              { label: "Tất cả", href: hrefFor(undefined) },
              ...[5, 4, 3, 2, 1].map((star) => ({ label: `${star} sao`, href: hrefFor(star), count: doctor.rating_distribution[star] ?? 0 })),
            ]}
          />
          <div className="mt-3">
            {reviews.error !== undefined ? (
              <LoadError message={reviews.error} />
            ) : reviews.data.items.length === 0 ? (
              <EmptyState icon={MessageSquareText} title="Chưa có đánh giá nào" description={rating ? `Chưa có ai chấm ${rating} sao cho bác sĩ này.` : "Bác sĩ chưa có đánh giá được duyệt."} />
            ) : (
              <>
                {reviews.data.items.map((review) => (
                  <ReviewItem key={review.id} review={review} />
                ))}
                <Pagination page={page} pageSize={reviews.data.page_size} total={reviews.data.total} unit="đánh giá" hrefFor={(target) => hrefFor(rating, target)} className="mt-4 border-t border-line pt-5" />
              </>
            )}
          </div>
        </section>
      </div>
    </>
  );
}
