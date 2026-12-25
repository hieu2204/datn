import { Stethoscope } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { PageHero } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/states";
import { loadDepartments } from "@/features/public/data";
import { DepartmentBrowser } from "@/features/public/departments/department-browser";
import { LoadError } from "@/features/public/load-error";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Chuyên khoa", description: "Các chuyên khoa đang nhận lịch khám trực tuyến." };

export default async function DepartmentsPage() {
  const { data, error } = await loadDepartments();
  return (
    <>
      <PageHero
        title="Chuyên khoa"
        icon={Stethoscope}
        breadcrumb={[{ label: "Trang chủ", href: "/" }, { label: "Chuyên khoa" }]}
        description={
          <>
            {data ? `${data.items.length} chuyên khoa đang nhận lịch. ` : ""}Chưa biết chọn khoa nào?{" "}
            <Link href="/tro-ly" className="font-semibold text-primary-700 underline-offset-4 hover:underline">
              Hỏi An Tâm AI
            </Link>
            .
          </>
        }
        image="/images/articles/bhyt.webp"
      />
      {error !== undefined ? (
        <LoadError message={error} className="py-20" />
      ) : data.items.length === 0 ? (
        <EmptyState className="py-20" title="Chưa có chuyên khoa nào" description="Danh mục đang được cập nhật. Cần hỗ trợ, gọi 1900 0000." />
      ) : (
        <DepartmentBrowser departments={data.items} />
      )}
    </>
  );
}
