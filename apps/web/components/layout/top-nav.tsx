"use client";

import { Menu, Phone } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { cn } from "@/lib/cn";
import { useMe } from "@/lib/session";
import { EMERGENCY_CALLS, HOTLINE, isActivePath, mainNav, telHref } from "@/lib/site";
import { Button } from "@/components/ui/button";
import { Drawer } from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { AccountMenu } from "./account-menu";
import { Logo } from "./logo";
import { ThemeToggle } from "./theme-toggle";

function MobileMenu({ pathname, isGuest }: { pathname: string; isGuest: boolean }) {
  const [open, setOpen] = useState(false);
  return (
    <Drawer
      open={open}
      onOpenChange={setOpen}
      title="Menu"
      trigger={
        <Button variant="ghost" size="icon" aria-label="Mở menu" className="lg:hidden">
          <Menu aria-hidden />
        </Button>
      }
    >
      {/* Bấm liên kết nào trong menu cũng đóng ngăn kéo, kể cả khi trỏ tới trang đang mở. */}
      <div
        className="flex min-h-full flex-col p-4"
        onClick={(event) => {
          if ((event.target as HTMLElement).closest("a")) setOpen(false);
        }}
      >
        <nav aria-label="Menu chính">
          <ul className="flex flex-col gap-1">
            {mainNav.map((link) => {
              const active = isActivePath(pathname, link.href);
              return (
                <li key={link.href}>
                  <Link
                    href={link.href}
                    aria-current={active ? "page" : undefined}
                    className={cn("flex min-h-12 items-center rounded-md px-4 font-medium", active ? "bg-primary-50 text-primary-700" : "text-ink hover:bg-muted")}
                  >
                    {link.label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
        <div className="mt-6 flex flex-col gap-3 border-t border-line pt-6">
          <Button asChild size="lg">
            <Link href="/dat-lich">Đặt lịch khám</Link>
          </Button>
          {isGuest && (
            <div className="grid grid-cols-2 gap-3">
              <Button asChild variant="secondary">
                <Link href="/dang-nhap">Đăng nhập</Link>
              </Button>
              <Button asChild variant="secondary">
                <Link href="/dang-ky">Đăng ký</Link>
              </Button>
            </div>
          )}
        </div>
        <div className="mt-auto flex flex-col gap-1 pt-8 text-sm">
          <p className="flex items-center justify-between pl-2 font-medium sm:hidden">
            Giao diện sáng, tối
            <ThemeToggle />
          </p>
          <a href={telHref(HOTLINE)} className="flex min-h-11 items-center gap-2 rounded-8 px-2 font-medium">
            <Phone aria-hidden className="size-4 text-primary-600" />
            Hotline {HOTLINE}
          </a>
          {EMERGENCY_CALLS.map((number) => (
            <a key={number} href={telHref(number)} className="flex min-h-11 items-center gap-2 rounded-8 px-2 font-semibold text-danger">
              <Phone aria-hidden className="size-4" />
              Cấp cứu {number}
            </a>
          ))}
        </div>
      </div>
    </Drawer>
  );
}

export function TopNav() {
  const pathname = usePathname();
  const { me, isLoading } = useMe();
  return (
    <header className="sticky top-0 z-40 border-b border-line bg-surface">
      <div className="container-page flex h-16 items-center justify-between gap-3 lg:h-17">
        <Logo />
        <nav aria-label="Menu chính" className="hidden lg:block">
          <ul className="flex items-center gap-1 xl:gap-2">
            {mainNav.map((link) => {
              const active = isActivePath(pathname, link.href);
              return (
                <li key={link.href}>
                  <Link
                    href={link.href}
                    aria-current={active ? "page" : undefined}
                    className={cn(
                      "flex h-10 items-center rounded-8 px-2.5 text-sm transition-colors hover:text-primary-700",
                      active ? "font-semibold text-ink" : "font-medium text-ink-muted",
                    )}
                  >
                    {link.label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
        <div className="flex items-center gap-1 sm:gap-2">
          <ThemeToggle className="hidden sm:inline-flex" />
          {isLoading && <Skeleton className="hidden h-10 w-28 sm:block" />}
          {me && (
            <>
              {me.role === "patient" && (
                <Button asChild className="hidden sm:inline-flex">
                  <Link href="/dat-lich">Đặt lịch khám</Link>
                </Button>
              )}
              <AccountMenu me={me} />
            </>
          )}
          {!isLoading && !me && (
            <>
              <Button asChild variant="ghost" className="hidden sm:inline-flex">
                <Link href="/dang-nhap">Đăng nhập</Link>
              </Button>
              <Button asChild className="hidden sm:inline-flex">
                <Link href="/dang-ky">Đăng ký</Link>
              </Button>
            </>
          )}
          <MobileMenu pathname={pathname} isGuest={!me} />
        </div>
      </div>
    </header>
  );
}
