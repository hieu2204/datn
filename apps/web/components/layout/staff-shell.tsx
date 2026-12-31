"use client";

import { BookOpen, Calendar, CalendarRange, ChartColumn, Clock, History, House, KeyRound, Link2, ListTodo, LogOut, Menu, MessageCircle, QrCode, ReceiptText, Settings, Star, Stethoscope, UserCog, Users, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { cn } from "@/lib/cn";
import { roleLabels } from "@/lib/labels";
import { trackActivity } from "@/lib/api/idle";
import { STAFF_PASSWORD, useLogout, useRequireRole } from "@/lib/session";
import type { Me, Role } from "@/lib/api/types";
import { Avatar } from "@/components/ui/avatar";
import { CountBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Drawer } from "@/components/ui/dialog";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/states";
import { toastError } from "@/components/ui/toast";
import { Logo, LogoMark } from "./logo";
import { MAIN_ID, SkipLink } from "./skip-link";
import { ThemeToggle } from "./theme-toggle";

type StaffRole = Exclude<Role, "patient">;

interface StaffNavItem {
  label: string;
  href: string;
  icon: LucideIcon;
}

export const staffNav: Record<StaffRole, readonly StaffNavItem[]> = {
  receptionist: [
    { label: "Tiếp nhận hôm nay", href: "/le-tan", icon: House },
    { label: "Cần xử lý", href: "/le-tan/can-xu-ly", icon: ListTodo },
    { label: "Hàng đợi", href: "/le-tan/hang-doi", icon: Clock },
    { label: "Check-in", href: "/le-tan/check-in", icon: QrCode },
    { label: "Đặt lịch hộ", href: "/le-tan/dat-ho", icon: Calendar },
    { label: "Thu phí", href: "/le-tan/thu-phi", icon: ReceiptText },
    { label: "Tra cứu bệnh nhân", href: "/le-tan/tra-cuu", icon: Users },
    { label: "Lịch bác sĩ", href: "/le-tan/lich-bac-si", icon: Stethoscope },
  ],
  doctor: [
    { label: "Lịch khám hôm nay", href: "/bs", icon: House },
    { label: "Lịch tuần", href: "/bs/tuan", icon: CalendarRange },
  ],
  admin: [
    { label: "Tổng quan", href: "/quan-tri", icon: ChartColumn },
    { label: "Bác sĩ và lịch làm việc", href: "/quan-tri/bac-si", icon: Stethoscope },
    { label: "Bảng giá dịch vụ", href: "/quan-tri/bang-gia", icon: ReceiptText },
    { label: "Tài khoản", href: "/quan-tri/tai-khoan", icon: UserCog },
    { label: "Duyệt nối hồ sơ", href: "/quan-tri/noi-ho-so", icon: Link2 },
    { label: "Kiểm duyệt đánh giá", href: "/quan-tri/danh-gia", icon: Star },
    { label: "Kho tri thức", href: "/quan-tri/tri-thuc", icon: BookOpen },
    { label: "Nhật ký trợ lý AI", href: "/quan-tri/log-ai", icon: MessageCircle },
    { label: "Nhật ký thao tác", href: "/quan-tri/nhat-ky", icon: History },
    { label: "Cài đặt hệ thống", href: "/quan-tri/cai-dat", icon: Settings },
  ],
};

/** Số việc đang chờ cạnh mục menu, khóa là `href`. Bằng 0 hoặc chưa biết thì không hiện. */
export type NavCounts = Partial<Record<string, number>>;

/** `rail`: cột 72px chỉ có icon ở 1024–1279, tự mở thành 256px từ 1280. */
function StaffNav({ me, role, counts, rail = false, onNavigate }: { me: Me; role: StaffRole; counts?: NavCounts; rail?: boolean; onNavigate?: () => void }) {
  const pathname = usePathname();
  const logout = useLogout();
  // Chữ vẫn nằm trong DOM để trình đọc màn hình đọc được khi chỉ hiện icon.
  const text = rail && "sr-only xl:not-sr-only";
  return (
    <div className="flex h-full flex-col bg-primary-900 p-4 text-on-dark">
      {rail && (
        <Link href={me.home_path} aria-label="Bệnh viện An Tâm, trang làm việc" className="mb-7 rounded-8 xl:hidden">
          <LogoMark className="size-10" />
        </Link>
      )}
      <Logo href={me.home_path} subtitle={roleLabels[role]} className={cn("mb-6 px-1", rail && "hidden xl:flex")} />
      <nav aria-label={`Menu ${roleLabels[role].toLocaleLowerCase("vi")}`}>
        <ul className="flex flex-col gap-1">
          {staffNav[role].map(({ label, href, icon: Icon }) => {
            const active = pathname === href;
            const count = counts?.[href] ?? 0;
            return (
              <li key={href}>
                <Link
                  href={href}
                  title={rail ? label : undefined}
                  aria-current={active ? "page" : undefined}
                  onClick={onNavigate}
                  className={cn(
                    "relative flex min-h-11 items-center gap-3 rounded-md px-3 text-sm font-medium transition-colors lg:min-h-10",
                    rail && "max-xl:justify-center max-xl:px-0",
                    active ? "bg-teal-50 text-primary-700" : "text-on-dark-muted hover:bg-on-dark/10 hover:text-on-dark",
                  )}
                >
                  <Icon aria-hidden className="size-4.5 shrink-0" />
                  <span className={cn(text)}>{label}</span>
                  <span data-testid="nav-count" className={cn("ml-auto empty:hidden", rail && "max-xl:absolute max-xl:-top-1 max-xl:right-0")}>
                    <CountBadge count={count} label="việc đang chờ" tone="danger" />
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
      <Link
        href={STAFF_PASSWORD}
        title={rail ? "Đổi mật khẩu" : undefined}
        onClick={onNavigate}
        className={cn(
          "mt-auto mb-2 flex min-h-11 items-center gap-3 rounded-md px-3 text-sm text-on-dark-muted transition-colors hover:bg-on-dark/10 hover:text-on-dark lg:min-h-10",
          rail && "max-xl:justify-center max-xl:px-0",
        )}
      >
        <KeyRound aria-hidden className="size-4.5 shrink-0" />
        <span className={cn(text)}>Đổi mật khẩu</span>
      </Link>
      <div className={cn("flex items-center gap-3 rounded-md bg-teal-50 p-2.5 text-ink", rail && "max-xl:flex-col max-xl:p-1.5")}>
        <Avatar name={me.full_name} className="size-8 bg-surface text-xs" />
        <div className="min-w-0 flex-1">
          <p className={cn("truncate text-sm font-medium", text)}>{me.full_name}</p>
          <button
            type="button"
            disabled={logout.isPending}
            data-testid="staff-logout"
            onClick={() => logout.mutate(undefined, { onError: toastError })}
            title={rail ? "Đăng xuất" : undefined}
            className={cn(
              "touch-target rounded-sm text-left text-13 text-ink-muted hover:text-primary-700 hover:underline",
              rail && "max-xl:grid max-xl:size-8 max-xl:place-items-center",
            )}
          >
            {rail && <LogOut aria-hidden className="size-4 xl:hidden" />}
            <span className={cn(text)}>Đăng xuất</span>
          </button>
        </div>
        {rail && <ThemeToggle />}
      </div>
    </div>
  );
}

/** Khung làm việc của lễ tân, bác sĩ, quản trị. Khách bị chuyển tới /nhan-vien/dang-nhap, sai vai trò thì báo rõ. */
export function StaffShell({ role, counts, children }: { role: StaffRole; counts?: NavCounts; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const { me, allowed, forbidden, isError, error, refetch } = useRequireRole(role);
  const router = useRouter();
  const mustChange = allowed && Boolean(me?.must_change_password);
  useEffect(() => {
    if (mustChange) router.replace(STAFF_PASSWORD);
  }, [mustChange, router]);

  // Chỉ phiên nhân viên hết hạn vì để máy không, nên chỉ khung này cần theo dõi.
  useEffect(trackActivity, []);

  if (isError) return <ErrorState error={error} onRetry={() => void refetch()} className="min-h-dvh justify-center" />;
  if (forbidden && me) {
    return (
      <ErrorState
        title={`Trang này dành cho ${roleLabels[role].toLocaleLowerCase("vi")}`}
        description={`Bạn đang đăng nhập với vai trò ${roleLabels[me.role].toLocaleLowerCase("vi")}.`}
        className="min-h-dvh justify-center"
        action={
          <Button asChild>
            <Link href={me.home_path}>Về trang của bạn</Link>
          </Button>
        }
      />
    );
  }
  if (!me || !allowed || mustChange) {
    return (
      <LoadingRegion className="flex min-h-dvh">
        <div className="hidden w-18 bg-primary-900 lg:block xl:w-64" />
        <div className="flex-1 p-8">
          <Skeleton className="h-9 w-64" />
          <Skeleton className="mt-8 h-80 rounded-16" />
        </div>
      </LoadingRegion>
    );
  }
  return (
    <div className="min-h-dvh bg-staff lg:pl-18 xl:pl-64">
      <SkipLink />
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-18 overflow-y-auto lg:block xl:w-64">
        <StaffNav me={me} role={role} counts={counts} rail />
      </aside>
      <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b border-line bg-surface px-4 lg:hidden">
        <Drawer
          open={open}
          onOpenChange={setOpen}
          side="left"
          title="Menu nhân viên"
          hideHeader
          className="w-64"
          trigger={
            <Button variant="ghost" size="icon" aria-label="Mở menu" className="-ml-2">
              <Menu aria-hidden />
            </Button>
          }
        >
          <StaffNav me={me} role={role} counts={counts} onNavigate={() => setOpen(false)} />
        </Drawer>
        <p className="truncate text-sm font-semibold">An Tâm · {roleLabels[role]}</p>
        <ThemeToggle className="-mr-2" />
      </header>
      <main id={MAIN_ID} tabIndex={-1} className="mx-auto max-w-[84rem] p-4 outline-none sm:p-6 lg:p-8">
        {children}
      </main>
    </div>
  );
}
