import { Calendar, MessageCircle, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { PageHero } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { Markdown } from "@/components/ui/markdown";
import { serverApi } from "@/lib/api/server";
import { load } from "./data";
import { LoadError } from "./load-error";
import { SourceBox, TrustNotice, withoutTitle } from "./reading";

type GuideId = "bhyt-2025" | "quy-trinh-kham";

interface GuidePageProps {
  guideId: GuideId;
  title: string;
  description: string;
  icon: LucideIcon;
  image: string;
  /** Hướng dẫn còn lại để đọc tiếp. */
  next: { href: string; label: string };
}

/** Bỏ số ở đầu mục: API lược mục chưa công bố nên dãy số bị hở. */
function withoutNumbers(markdown: string) {
  return markdown.replace(/^(#{2,} )\d+\. /gm, "$1");
}

export async function GuidePage({ guideId, title, description, icon, image, next }: GuidePageProps) {
  const { data: guide, error } = await load(serverApi.get("/guides/{guide_id}", { params: { guide_id: guideId } }));
  return (
    <>
      <PageHero title={title} icon={icon} description={description} image={image} breadcrumb={[{ label: "Trang chủ", href: "/" }, { label: "Hướng dẫn" }, { label: title }]} />
      {error !== undefined ? (
        <LoadError message={error} className="py-20" />
      ) : (
        <div className="container-page grid grid-cols-1 items-start gap-6 py-8 lg:grid-cols-[minmax(0,1fr)_21rem] lg:gap-8 lg:py-10">
          <article className="rounded-lg border border-line bg-surface p-5 shadow-xs sm:p-8 lg:p-10">
            <TrustNotice status={guide.status} className="mb-7" />
            <Markdown className="max-w-3xl">{withoutNumbers(withoutTitle(guide.body_md))}</Markdown>
          </article>
          <aside aria-label="Thông tin thêm" className="flex flex-col gap-5 lg:sticky lg:top-24">
            <section className="rounded-lg bg-cta p-6 text-on-dark shadow-md">
              <h2 className="text-lg font-semibold">Sẵn sàng đặt lịch?</h2>
              <p className="mt-1.5 text-sm text-on-dark-muted">Chọn bác sĩ, ngày và giờ còn trống. Không mất phí đặt lịch.</p>
              <div className="mt-5 flex flex-col gap-2.5">
                <Button asChild variant="on-dark" fullWidth>
                  <Link href="/dat-lich">
                    <Calendar aria-hidden />
                    Đặt lịch khám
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
            <SourceBox status={guide.status} updatedAt={guide.updated_at} sources={guide.sources} />
            <Button asChild variant="secondary" fullWidth>
              <Link href={next.href}>{next.label}</Link>
            </Button>
          </aside>
        </div>
      )}
    </>
  );
}
