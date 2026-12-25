import { MessageCircle } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { Breadcrumb } from "@/components/ui/breadcrumb";
import { Button } from "@/components/ui/button";
import { Markdown } from "@/components/ui/markdown";
import { ArticleImage, ArticleMeta } from "@/features/public/article-card";
import { load, loadArticle } from "@/features/public/data";
import { LoadError } from "@/features/public/load-error";
import { SourceBox, TrustNotice, withoutTitle } from "@/features/public/reading";
import { serverApi } from "@/lib/api/server";

export const dynamic = "force-dynamic";

interface Props {
  params: Promise<{ slug: string }>;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { data } = await loadArticle((await params).slug);
  return { title: data?.title ?? "Cẩm nang sức khỏe", description: data?.summary };
}

export default async function ArticlePage({ params }: Props) {
  const { slug } = await params;
  const [{ data: article, error }, others] = await Promise.all([loadArticle(slug), load(serverApi.get("/articles", { query: { page_size: 20 } }))]);
  if (error !== undefined) return <LoadError message={error} className="py-24" />;
  const more = others.data?.items
    .filter((item) => item.slug !== article.slug)
    .toSorted((a, b) => Number(b.department?.id === article.department?.id) - Number(a.department?.id === article.department?.id))
    .slice(0, 3);
  return (
    <div className="container-page py-6 lg:py-8">
      <Breadcrumb items={[{ label: "Trang chủ", href: "/" }, { label: "Cẩm nang", href: "/cam-nang" }, { label: article.title }]} />
      <div className="mt-5 grid grid-cols-1 items-start gap-6 lg:grid-cols-[minmax(0,1fr)_21rem] lg:gap-8">
        <article className="overflow-hidden rounded-lg border border-line bg-surface shadow-xs">
          <ArticleImage article={article} priority sizes="(min-width: 1024px) 65vw, 100vw" className="h-48 sm:h-72 lg:h-88" />
          <div className="p-5 sm:p-8 lg:p-10">
            <ArticleMeta article={article} />
            <h1 className="mt-3 max-w-3xl text-3xl font-bold lg:text-4xl">{article.title}</h1>
            <p className="mt-4 max-w-3xl text-lg text-ink-muted">{article.summary}</p>
            <TrustNotice status={article.review_status} className="mt-6 max-w-3xl" />
            <Markdown className="mt-7 max-w-3xl">{withoutTitle(article.body_md)}</Markdown>
          </div>
        </article>
        <aside aria-label="Thông tin thêm" className="flex flex-col gap-5 lg:sticky lg:top-24">
          <SourceBox status={article.review_status} updatedAt={article.updated_at} sources={article.sources.map((title) => ({ title, ref: null }))} />
          <section className="rounded-lg bg-cta p-6 text-on-dark shadow-md">
            <h2 className="text-lg font-semibold">Cần gặp bác sĩ?</h2>
            <p className="mt-1.5 text-sm text-on-dark-muted">Xem bác sĩ còn giờ trống hoặc mô tả triệu chứng để được gợi ý khoa.</p>
            <div className="mt-5 flex flex-col gap-2.5">
              <Button asChild variant="on-dark" fullWidth>
                <Link href={article.department ? `/bac-si?khoa=${article.department.id}` : "/bac-si"}>
                  {article.department ? `Bác sĩ ${article.department.name}` : "Tìm bác sĩ"}
                </Link>
              </Button>
              <Button asChild variant="on-dark-outline" fullWidth>
                <Link href="/tro-ly">
                  <MessageCircle aria-hidden />
                  Hỏi An Tâm AI
                </Link>
              </Button>
            </div>
          </section>
          {more && more.length > 0 && (
            <section aria-labelledby="bai-khac" className="rounded-lg border border-line bg-surface p-5 shadow-xs">
              <h2 id="bai-khac" className="font-semibold">
                Bài khác
              </h2>
              <ul className="mt-2 divide-y divide-line">
                {more.map((item) => (
                  <li key={item.slug} className="group relative flex items-center gap-3.5 py-3.5 last:pb-0">
                    <ArticleImage article={item} sizes="5rem" className="size-16 shrink-0 rounded-md" />
                    <Link href={`/cam-nang/${item.slug}`} className="rounded-sm text-sm font-medium group-hover:text-primary-700 after:absolute after:inset-0">
                      {item.title}
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </aside>
      </div>
    </div>
  );
}
