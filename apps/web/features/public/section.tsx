import { ArrowRight } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import motion from "./motion.module.css";

/** Liên kết chữ có mũi tên chạy khi rê chuột. */
export function ArrowLink({ href, children, className }: { href: string; children: ReactNode; className?: string }) {
  return (
    <Link href={href} className={cn("group touch-target inline-flex w-fit items-center gap-1.5 rounded-sm text-sm font-semibold text-ink transition-colors hover:text-primary-700", className)}>
      {children}
      <ArrowRight aria-hidden className="size-4 transition-transform group-hover:translate-x-1" />
    </Link>
  );
}

interface SectionProps {
  id: string;
  title: ReactNode;
  eyebrow?: string;
  description?: ReactNode;
  /** Liên kết bên phải tiêu đề. */
  link?: { href: string; label: string };
  tone?: "page" | "surface" | "tint";
  children: ReactNode;
  className?: string;
}

const tones = { page: "bg-page", surface: "bg-surface", tint: "bg-primary-50" };

/** Một dải nội dung của trang chủ, có tiêu đề nối với vùng bằng aria-labelledby. */
export function Section({ id, title, eyebrow, description, link, tone = "page", children, className }: SectionProps) {
  return (
    <section aria-labelledby={`${id}-title`} className={tones[tone]}>
      <div className={cn("container-page py-12 lg:py-20", className)}>
        <div className="mb-7 flex flex-wrap items-end justify-between gap-x-6 gap-y-3 lg:mb-10">
          <div>
            {eyebrow && <p className="eyebrow mb-2 text-primary-700">{eyebrow}</p>}
            <h2 id={`${id}-title`} className="text-2xl font-bold lg:text-4xl">
              {title}
            </h2>
            {description && <p className="mt-2 max-w-2xl text-ink-muted">{description}</p>}
          </div>
          {link && <ArrowLink href={link.href}>{link.label}</ArrowLink>}
        </div>
        <div className={motion.rise}>{children}</div>
      </div>
    </section>
  );
}
