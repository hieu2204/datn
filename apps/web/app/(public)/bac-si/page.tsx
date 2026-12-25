import { dehydrate, HydrationBoundary, QueryClient } from "@tanstack/react-query";
import { Stethoscope } from "lucide-react";
import type { Metadata } from "next";
import { PageHero } from "@/components/layout/page-header";
import { DoctorNameSearch, DoctorSearch } from "@/features/public/doctors/doctor-search";
import { DEPARTMENTS_KEY, doctorsKey, HOSPITAL_KEY, parseFilters, toQuery } from "@/features/public/doctors/filters";
import { serverApi } from "@/lib/api/server";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Tìm bác sĩ", description: "Lọc bác sĩ theo chuyên khoa, ngày khám, buổi, học vị và phí khám." };

export default async function DoctorsPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const params = new URLSearchParams(Object.entries(await searchParams).flatMap(([key, value]) => [value ?? []].flat().map((item) => [key, item])));
  const query = toQuery(parseFilters(params));
  // Tải trước ở máy chủ để có danh sách ngay lần vẽ đầu; lỗi thì trình duyệt tự gọi lại và hiện Thử lại.
  const client = new QueryClient();
  await Promise.all([
    client.prefetchQuery({ queryKey: doctorsKey(query), queryFn: () => serverApi.get("/doctors", { query }) }),
    client.prefetchQuery({ queryKey: DEPARTMENTS_KEY, queryFn: () => serverApi.get("/departments") }),
    client.prefetchQuery({ queryKey: HOSPITAL_KEY, queryFn: () => serverApi.get("/hospital") }),
  ]);
  return (
    <>
      <PageHero
        title="Tìm bác sĩ"
        icon={Stethoscope}
        breadcrumb={[{ label: "Trang chủ", href: "/" }, { label: "Bác sĩ" }]}
        description="Lọc theo chuyên khoa, ngày khám và buổi. Giờ trống cập nhật theo thời gian thực."
        image="/images/hero/consult.webp"
      >
        <DoctorNameSearch />
      </PageHero>
      <HydrationBoundary state={dehydrate(client)}>
        <DoctorSearch />
      </HydrationBoundary>
    </>
  );
}
