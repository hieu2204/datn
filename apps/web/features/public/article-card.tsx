import { Clock, FileText } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { cn } from "@/lib/cn";
import type { Article } from "@/lib/api/types";
import { DeptIcon } from "@/components/domain/dept-icon";

/** Ảnh bài viết; bài chưa có ảnh thì dùng nền chuyển màu và icon khoa. */
export function ArticleImage({ article, sizes, className, priority = false }: { article: Pick<Article, "image_url" | "department">; sizes: string; className?: string; priority?: boolean }) {
  return (
    <span className={cn("relative flex items-center justify-center overflow-hidden bg-hero", className)}>
      {article.image_url ? (
        <Image src={article.image_url} alt="" fill preload={priority} sizes={sizes} className="object-cover transition-transform duration-(--duration-card) ease-out group-hover:scale-105 dark:brightness-90" />
      ) : article.department ? (
        <DeptIcon id={article.department.id} size="lg" className="shadow-sm" />
      ) : (
        <FileText aria-hidden className="size-10 text-primary-600" strokeWidth={1.5} />
      )}
    </span>
  );
}

export function ArticleMeta({ article, className }: { article: Pick<Article, "department" | "read_minutes">; className?: string }) {
  return (
    <span className={cn("flex flex-wrap items-center gap-x-4 gap-y-1 text-13 text-ink-muted", className)}>
      <span className="eyebrow text-primary-700">{article.department?.name ?? "Sức khỏe chung"}</span>
      {article.read_minutes !== null && (
        <span className="inline-flex items-center gap-1.5">
          <Clock aria-hidden className="size-3.5" />
          {article.read_minutes} phút đọc
        </span>
      )}
    </span>
  );
}

export function ArticleCard({ article, as: Heading = "h2" }: { article: Article; as?: "h2" | "h3" }) {
  return (
    <article className="group relative flex h-full flex-col overflow-hidden rounded-lg border border-line bg-surface shadow-xs transition-[border-color,box-shadow,transform] duration-(--duration-card) ease-out hover:-translate-y-1 hover:border-primary-200 hover:shadow-md">
      <ArticleImage article={article} sizes="(min-width: 1024px) 30vw, (min-width: 640px) 50vw, 100vw" className="aspect-2/1" />
      <div className="flex flex-1 flex-col p-5 lg:p-6">
        <ArticleMeta article={article} />
        <Heading className="mt-3 text-lg font-semibold group-hover:text-primary-700">
          <Link href={`/cam-nang/${article.slug}`} className="rounded-sm after:absolute after:inset-0">
            {article.title}
          </Link>
        </Heading>
        <p className="mt-2 line-clamp-3 text-sm text-ink-muted">{article.summary}</p>
      </div>
    </article>
  );
}
