import { CalendarSearch, MapPin, MessageCircle, Users } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";
import { DeptIcon } from "@/components/domain/dept-icon";
import { DoctorCard } from "@/components/domain/doctor-card";
import { Breadcrumb } from "@/components/ui/breadcrumb";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/states";
import { ArticleCard } from "@/features/public/article-card";
import { load, loadDepartment } from "@/features/public/data";
import { LoadError } from "@/features/public/load-error";
import { serverApi } from "@/lib/api/server";
import { EMERGENCY_TEXT } from "@/lib/site";

export const dynamic = "force-dynamic";

interface Props {
  params: Promise<{ id: string }>;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { data } = await loadDepartment((await params).id);
  return { title: data ? `Khoa ${data.name}` : "Chuyên khoa", description: data?.description };
}

/** Bài đọc thêm là phần phụ: không có hoặc lỗi thì ẩn cả khối. */
async function RelatedArticles({ departmentId, name }: { departmentId: string; name: string }) {
  const { data } = await load(serverApi.get("/articles", { query: { department_id: departmentId, page_size: 3 } }));
  if (!data?.items.length) return null;
  return (
    <section aria-labelledby="doc-them" className="mt-12">
      <h2 id="doc-them" className="mb-5 text-2xl font-bold">
        Đọc thêm về {name}
      </h2>
      <ul className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {data.items.map((article) => (
          <li key={article.slug}>
            <ArticleCard article={article} as="h3" />
          </li>
        ))}
      </ul>
    </section>
  );
}

export default async function DepartmentPage({ params }: Props) {
  const { id } = await params;
  const { data: department, error } = await loadDepartment(id);
  if (error !== undefined) return <LoadError message={error} className="py-24" />;
  return (
    <>
      <section className="relative isolate overflow-hidden bg-primary-50 lg:rounded-br-[4.5rem]">
        <div aria-hidden className="absolute -top-28 right-10 -z-10 hidden size-104 items-center justify-center rounded-full bg-primary-100/50 lg:flex">
          <DeptIcon id={department.id} appearance="plain" className="size-40 opacity-25" />
        </div>
        <div className="container-page py-8 lg:py-12">
          <Breadcrumb items={[{ label: "Trang chủ", href: "/" }, { label: "Chuyên khoa", href: "/chuyen-khoa" }, { label: department.name }]} />
          <div className="mt-6 flex flex-col gap-5 sm:flex-row">
            <DeptIcon id={department.id} size="lg" className="size-18 shadow-sm [&_svg]:size-9" />
            <div className="max-w-2xl">
              <h1 className="text-3xl font-bold lg:text-4xl">Khoa {department.name}</h1>
              <p className="mt-2 text-ink-muted lg:text-lg">{department.description}</p>
              <p className="mt-4 flex flex-wrap gap-x-6 gap-y-2 text-sm font-medium">
                <span className="flex items-center gap-2">
                  <MapPin aria-hidden className="size-4.5 text-primary-600" />
                  {department.location}
                </span>
                <span className="flex items-center gap-2">
                  <Users aria-hidden className="size-4.5 text-primary-600" />
                  {department.doctor_count} bác sĩ
                </span>
              </p>
              <div className="mt-6 flex flex-wrap gap-3">
                <Button asChild size="lg">
                  <Link href={`/dat-lich?khoa=${department.id}`}>Đặt lịch khoa này</Link>
                </Button>
                <Button asChild size="lg" variant="secondary">
                  <Link href={`/bac-si?khoa=${department.id}`}>
                    <CalendarSearch aria-hidden />
                    Lọc theo ngày khám
                  </Link>
                </Button>
              </div>
            </div>
          </div>
        </div>
      </section>

      <div className="container-page py-8 lg:py-12">
        {department.symptoms.length > 0 && (
          <section aria-labelledby="khi-nao-kham" className="mb-10 grid grid-cols-1 gap-5 rounded-lg border border-line bg-surface p-5 shadow-xs lg:grid-cols-[1fr_auto] lg:items-center lg:p-7">
            <div>
              <h2 id="khi-nao-kham" className="text-lg font-semibold">
                Nên khám khoa này khi có
              </h2>
              <ul className="mt-3 flex flex-wrap gap-2">
                {department.symptoms.map((symptom) => (
                  <li key={symptom} className="rounded-full bg-muted px-3.5 py-1.5 text-sm font-medium first-letter:uppercase">
                    {symptom}
                  </li>
                ))}
              </ul>
              <p className="mt-3 text-13 text-ink-muted">Thông tin tham khảo. Khó thở nặng, đau ngực dữ dội, yếu liệt đột ngột: gọi {EMERGENCY_TEXT} ngay.</p>
            </div>
            <Button asChild variant="soft">
              <Link href="/tro-ly">
                <MessageCircle aria-hidden />
                Chưa chắc? Hỏi An Tâm AI
              </Link>
            </Button>
          </section>
        )}
        <h2 className="mb-5 text-2xl font-bold">Bác sĩ khoa {department.name}</h2>
        {department.doctors.length === 0 ? (
          <EmptyState
            className="rounded-lg border border-line bg-surface shadow-xs"
            title="Khoa chưa có bác sĩ nhận lịch trực tuyến"
            description="Bạn có thể gọi 1900 0000 để được hỗ trợ đặt lịch."
          />
        ) : (
          <ul className="flex flex-col gap-4">
            {department.doctors.map((doctor) => (
              <li key={doctor.id}>
                <DoctorCard doctor={doctor} />
              </li>
            ))}
          </ul>
        )}
        <Suspense fallback={<Skeleton className="mt-12 h-64 rounded-lg" />}>
          <RelatedArticles departmentId={department.id} name={department.name} />
        </Suspense>
      </div>
    </>
  );
}
