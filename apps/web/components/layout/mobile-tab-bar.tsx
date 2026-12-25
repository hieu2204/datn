"use client";

import { Calendar, Clock, Search, User } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/cn";
import { AiMark } from "./logo";

const tabs = [
  { label: "Khám phá", href: "/", icon: Search },
  { label: "Đặt lịch", href: "/dat-lich", icon: Calendar },
  { label: "Trợ lý", href: "/tro-ly", icon: null },
  { label: "Lịch hẹn", href: "/tai-khoan/lich-hen", icon: Clock },
  { label: "Tài khoản", href: "/tai-khoan", icon: User },
] as const;

/** Mục khớp dài nhất thắng: /tai-khoan/lich-hen không làm sáng cả "Tài khoản". */
function activeHref(pathname: string): string {
  const matches = tabs.filter(({ href }) => pathname === href || (href !== "/" && pathname.startsWith(`${href}/`)));
  return matches.sort((a, b) => b.href.length - a.href.length)[0]?.href ?? "/";
}

export function MobileTabBar() {
  const active = activeHref(usePathname());
  return (
    <nav aria-label="Menu nhanh" className="fixed inset-x-0 bottom-0 z-40 border-t border-line bg-surface pb-[env(safe-area-inset-bottom)] md:hidden">
      <ul className="mx-auto grid h-16 max-w-lg grid-cols-5">
        {tabs.map(({ label, href, icon: Icon }) => {
          const current = href === active;
          return (
            <li key={href}>
              <Link
                href={href}
                aria-current={current ? "page" : undefined}
                className={cn(
                  "flex h-full flex-col items-center justify-end gap-1 pb-2 text-13 whitespace-nowrap focus-visible:-outline-offset-2",
                  current ? "font-medium text-primary-700" : "text-ink-muted",
                )}
              >
                {Icon ? <Icon aria-hidden className={cn("size-5.5", current && "text-primary-600")} strokeWidth={1.75} /> : <AiMark className="-mt-6 size-11 rounded-md shadow-md" />}
                {label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
