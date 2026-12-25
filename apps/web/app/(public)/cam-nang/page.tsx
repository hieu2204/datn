import { BookOpen } from "lucide-react";
import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { PageHero } from "@/components/layout/page-header";
import { Pagination } from "@/components/ui/pagination";
import { EmptyState } from "@/components/ui/states";
import { TabLinks } from "@/components/ui/tabs";
import { ArticleCard } from "@/features/public/article-card";
import { load, loadDepartments } from "@/features/public/data";
import { LoadError } from "@/features/public/load-error";
import { lastPageIfPast } from "@/features/public/pages";
import { TrustNotice } from "@/features/public/reading";
import { serverApi } from "@/lib/api/server";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Cẩm nang sức khỏe", description: "Chuẩn bị trước khi khám và xét nghiệm. Nội dung minh họa, chưa được bác sĩ rà soát." };

const PAGE_SIZE = 9;

export default async function ArticlesPage({ searchParams }: { searchParams: Promise<{ khoa?: string | string[]; trang?: string | string[] }> }) {
  const { khoa, trang } = await searchParams;
  const departmentId = typeof khoa === "string" && khoa ? khoa : undefined;
  const page = Math.min(1000, Math.max(1, Math.trunc(Number(trang)) || 1));
  const [{ data, error }, all, departments] = await Promise.all([
    load(serverApi.get("/articles", { query: { department_id: departmentId, page, page_size: PAGE_SIZE } })),
    load(serverApi.get("/articles", { query: { page_size: 100 } })),
    loadDepartments(),
  ]);
  // Chỉ mời lọc theo khoa đang có bài.
  const withArticles = new Set(all.data?.items.map(({ department }) => department?.id));
  const filters = departments.data?.items.filter(({ id }) => withArticles.has(id)) ?? [];
  const hrefFor = (id: string | undefined, target = 1) => {
    const query = new URLSearchParams({ ...(id && { khoa: id }), ...(target > 1 && { trang: String(target) }) });
    return query.size ? `/cam-nang?${query}` : "/cam-nang";
  };
  const lastPage = data && lastPageIfPast(data);
  if (lastPage) redirect(hrefFor(departmentId, lastPage));
  return (
    <>
      <PageHero
        title="Cẩm nang sức khỏe"
        icon={BookOpen}
        breadcrumb={[{ label: "Trang chủ", href: "/" }, { label: "Cẩm nang" }]}
        description="Chuẩn bị gì trước khi khám, xét nghiệm và khi nào cần đi viện."
        image="/images/articles/tre-sot.webp"
      />
      <div className="container-page py-8 lg:py-10">
        <TrustNotice status="unreviewed" />
        {filters.length > 1 && (
          <TabLinks
            appearance="pill"
            aria-label="Lọc theo chuyên khoa"
            className="mt-5"
            current={hrefFor(departmentId)}
            items={[{ label: "Tất cả", href: hrefFor(undefined) }, ...filters.map(({ id, name }) => ({ label: name, href: hrefFor(id) }))]}
          />
        )}
        {error !== undefined ? (
          <LoadError message={error} className="py-20" />
        ) : data.items.length === 0 ? (
          <EmptyState icon={BookOpen} className="py-20" title="Chưa có bài viết" description="Khoa này chưa có bài. Hãy xem các bài khác trong cẩm nang." />
        ) : (
          <>
            <ul className="mt-6 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 lg:gap-6">
              {data.items.map((article) => (
                <li key={article.slug}>
                  <ArticleCard article={article} />
                </li>
              ))}
            </ul>
            <Pagination page={data.page} pageSize={data.page_size} total={data.total} unit="bài viết" hrefFor={(target) => hrefFor(departmentId, target)} className="mt-8" />
          </>
        )}
      </div>
    </>
  );
}
