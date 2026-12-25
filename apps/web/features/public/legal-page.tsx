import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { PageHero } from "@/components/layout/page-header";

export interface LegalSection {
  id: string;
  title: string;
  content: ReactNode;
}

interface LegalPageProps {
  title: string;
  description: string;
  icon: LucideIcon;
  updated: string;
  sections: readonly LegalSection[];
}

/** Trang văn bản dài: mục lục dính bên trái, từng điều đánh số. */
export function LegalPage({ title, description, icon, updated, sections }: LegalPageProps) {
  return (
    <>
      <PageHero title={title} icon={icon} description={description} breadcrumb={[{ label: "Trang chủ", href: "/" }, { label: title }]} />
      <div className="container-page grid grid-cols-1 items-start gap-6 py-8 lg:grid-cols-[19rem_minmax(0,1fr)] lg:gap-8 lg:py-10">
        <nav aria-label="Mục lục" className="rounded-lg border border-line bg-surface p-4 shadow-xs lg:sticky lg:top-24">
          <ol className="flex flex-col">
            {sections.map((section, index) => (
              <li key={section.id}>
                <a href={`#${section.id}`} className="flex min-h-11 items-center gap-3 rounded-8 px-3 text-sm font-medium text-ink-muted transition-colors hover:bg-primary-50 hover:text-primary-700 lg:min-h-10">
                  <span aria-hidden className="w-4 text-primary-600 tabular-nums">
                    {index + 1}
                  </span>
                  {section.title}
                </a>
              </li>
            ))}
          </ol>
        </nav>
        <article className="rounded-lg border border-line bg-surface p-5 shadow-xs sm:p-8 lg:p-10">
          <p className="text-13 text-ink-muted">Cập nhật {updated}. Áp dụng cho bản demo của đồ án tốt nghiệp, không phải văn bản của một cơ sở y tế có thật.</p>
          {sections.map((section, index) => (
            <section key={section.id} id={section.id} aria-labelledby={`${section.id}-title`} className="mt-9 max-w-3xl scroll-mt-24">
              <h2 id={`${section.id}-title`} className="flex gap-3 text-xl font-semibold">
                <span aria-hidden className="text-primary-600 tabular-nums">
                  {index + 1}.
                </span>
                {section.title}
              </h2>
              <div className="mt-3 flex flex-col gap-3 text-ink-muted [&_strong]:font-semibold [&_strong]:text-ink [&_ul]:flex [&_ul]:list-disc [&_ul]:flex-col [&_ul]:gap-2 [&_ul]:pl-5 [&_ul]:marker:text-primary-600">
                {section.content}
              </div>
            </section>
          ))}
        </article>
      </div>
    </>
  );
}

const linkClasses = "font-medium text-primary-700 underline underline-offset-4 hover:text-primary-600";

export function MailLink({ address }: { address: string }) {
  return (
    <a href={`mailto:${address}`} className={linkClasses}>
      {address}
    </a>
  );
}

export const legalLink = linkClasses;
