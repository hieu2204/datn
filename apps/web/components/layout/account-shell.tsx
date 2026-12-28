"use client";

import { Bell, Calendar, House, LogOut, MessageCircle, Settings, Users } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCallback, type ReactNode } from "react";
import { cn } from "@/lib/cn";
import { useLogout, useRequireRole } from "@/lib/session";
import { Avatar } from "@/components/ui/avatar";
import { CountBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/states";
import { toastError } from "@/components/ui/toast";

const items = [
  { label: "Tổng quan", href: "/tai-khoan", icon: House, exact: true },
  { label: "Lịch của tôi", href: "/tai-khoan/lich-hen", icon: Calendar },
  { label: "Hồ sơ người khám", href: "/tai-khoan/ho-so", icon: Users },
  { label: "Thông báo", href: "/tai-khoan/thong-bao", icon: Bell },
  { label: "Lịch sử trò chuyện AI", href: "/tro-ly", icon: MessageCircle },
  { label: "Cài đặt tài khoản", href: "/tai-khoan/cai-dat", icon: Settings },
];

const itemClasses = "flex min-h-11 w-full items-center gap-3 rounded-8 px-3 text-sm font-medium whitespace-nowrap transition-colors lg:min-h-10 [&_svg]:size-4.5 [&_svg]:shrink-0";

interface AccountShellProps {
  children: ReactNode;
  /** Ẩn cột menu ở trang cần bề ngang (danh sách lịch, đổi lịch); vẫn gác đăng nhập. */
  sidebar?: boolean;
}

/** Vùng tài khoản bệnh nhân, đặt bên trong PublicShell. Khách bị chuyển tới /dang-nhap?next=. */
export function AccountShell({ children, sidebar = true }: AccountShellProps) {
  const pathname = usePathname();
  const { me, allowed, forbidden, isError, error, refetch } = useRequireRole("patient");
  const logout = useLogout();
  // Màn hẹp menu là một hàng cuộn ngang: đưa mục đang mở vào tầm nhìn.
  const revealActive = useCallback(
    (list: HTMLUListElement | null) => {
      const link = list?.querySelector<HTMLElement>(`a[href="${pathname}"]`);
      if (list && link?.parentElement) list.scrollLeft = link.parentElement.offsetLeft - (list.clientWidth - link.offsetWidth) / 2;
    },
    [pathname],
  );

  if (isError) return <ErrorState error={error} onRetry={() => void refetch()} className="py-24" />;
  if (forbidden && me) {
    return (
      <ErrorState
        title="Trang này dành cho bệnh nhân"
        description="Bạn đang đăng nhập bằng tài khoản nhân viên."
        className="py-24"
        action={
          <Button asChild>
            <Link href={me.home_path}>Về trang làm việc</Link>
          </Button>
        }
      />
    );
  }
  if (!me || !allowed) {
    return (
      <LoadingRegion className="container-page grid gap-6 py-10 lg:grid-cols-[17rem_1fr]">
        <Skeleton className="hidden h-96 rounded-md lg:block" />
        <Skeleton className="h-96 rounded-md" />
      </LoadingRegion>
    );
  }
  if (!sidebar) return <div className="container-page py-6 lg:py-8">{children}</div>;

  return (
    <div className="container-page grid grid-cols-1 items-start gap-6 py-6 lg:grid-cols-[17rem_minmax(0,1fr)] lg:py-8">
      <aside className="min-w-0 rounded-md border border-line bg-surface p-2 shadow-xs lg:sticky lg:top-24 lg:p-3">
        <div className="hidden items-center gap-3 border-b border-line px-2 pt-2 pb-4 lg:flex">
          <Avatar name={me.full_name} size="md" tone="primary" className="size-11" />
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold">{me.full_name}</p>
            <p className="truncate text-13 text-ink-muted">{me.email}</p>
          </div>
        </div>
        <nav aria-label="Menu tài khoản">
          <ul ref={revealActive} className="relative flex gap-1 overflow-x-auto scrollbar-none lg:mt-2 lg:flex-col">
            {items.map(({ label, href, icon: Icon, exact }) => {
              const active = pathname === href || (!exact && pathname.startsWith(`${href}/`));
              return (
                <li key={href}>
                  <Link href={href} aria-current={active ? "page" : undefined} className={cn(itemClasses, active ? "bg-primary-50 text-primary-700" : "text-ink hover:bg-muted")}>
                    <Icon aria-hidden />
                    <span className="flex-1">{label}</span>
                    {href === "/tai-khoan/thong-bao" && <CountBadge count={me.unread_notifications} label="thông báo chưa đọc" tone="danger" />}
                  </Link>
                </li>
              );
            })}
            <li className="hidden lg:block">
              <button type="button" disabled={logout.isPending} onClick={() => logout.mutate(undefined, { onError: toastError })} className={cn(itemClasses, "text-danger hover:bg-danger-bg")}>
                <LogOut aria-hidden />
                Đăng xuất
              </button>
            </li>
          </ul>
        </nav>
      </aside>
      <div className="min-w-0">{children}</div>
    </div>
  );
}
