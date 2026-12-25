import type { Metadata } from "next";
import { Suspense } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { loadDoctor, loadHospital } from "@/features/public/data";
import { BookingCard } from "@/features/public/doctors/booking-card";
import { LatestReviews, ProfileDetails, ProfileHero } from "@/features/public/doctors/doctor-profile";
import { SectionNav } from "@/features/public/doctors/section-nav";
import { LoadError } from "@/features/public/load-error";

export const dynamic = "force-dynamic";

interface Props {
  params: Promise<{ id: string }>;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { data } = await loadDoctor((await params).id);
  return { title: data ? `${data.display_name}, khoa ${data.department.name}` : "Hồ sơ bác sĩ" };
}

const sections = [
  { id: "gioi-thieu", label: "Giới thiệu" },
  { id: "lich-lam-viec", label: "Lịch làm việc" },
  { id: "danh-gia", label: "Đánh giá" },
];

export default async function DoctorPage({ params }: Props) {
  const { id } = await params;
  const [{ data: doctor, error }, hospital] = await Promise.all([loadDoctor(id), loadHospital()]);
  if (error !== undefined) return <LoadError message={error} className="py-24" />;
  return (
    <>
      <ProfileHero doctor={doctor} />
      <SectionNav items={sections} />
      <div className="container-page grid grid-cols-1 items-start gap-6 py-7 lg:grid-cols-[minmax(0,1fr)_25rem] lg:py-9">
        <div className="lg:sticky lg:top-34 lg:order-last">
          <BookingCard doctor={doctor} cancelHours={hospital.data?.policies.change_cancel_min_hours ?? null} />
        </div>
        <ProfileDetails
          doctor={doctor}
          reviews={
            <Suspense fallback={<Skeleton className="mt-6 h-40 rounded-md" />}>
              <LatestReviews doctor={doctor} />
            </Suspense>
          }
        />
      </div>
    </>
  );
}
