import Link from "next/link";
import { Fragment } from "react";
import { cn } from "@/lib/cn";

interface BreadcrumbProps {
  /** Mục cuối là trang hiện tại, không cần `href`. */
  items: readonly { label: string; href?: string }[];
  className?: string;
}

export function Breadcrumb({ items, className }: BreadcrumbProps) {
  return (
    <nav aria-label="Đường dẫn" className={className}>
      <ol className="flex flex-wrap items-center gap-x-1.5 text-13 text-primary-700">
        {items.map((item, index) => {
          const isLast = index === items.length - 1;
          return (
            <Fragment key={`${item.label}-${index}`}>
              <li className={cn(isLast && "min-w-0 truncate")}>
                {item.href && !isLast ? (
                  <Link href={item.href} className="touch-target rounded-sm underline-offset-4 hover:underline">
                    {item.label}
                  </Link>
                ) : (
                  <span aria-current={isLast ? "page" : undefined}>{item.label}</span>
                )}
              </li>
              {!isLast && (
                <li aria-hidden className="text-ink-muted">
                  /
                </li>
              )}
            </Fragment>
          );
        })}
      </ol>
    </nav>
  );
}
