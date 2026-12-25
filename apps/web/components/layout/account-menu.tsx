"use client";

import { Bell, Calendar, ChevronDown, House, LogOut, Settings, Users } from "lucide-react";
import { Avatar } from "@/components/ui/avatar";
import { DropdownMenu, type MenuItem } from "@/components/ui/dropdown-menu";
import { toastError } from "@/components/ui/toast";
import { roleLabels } from "@/lib/labels";
import { useLogout } from "@/lib/session";
import type { Me } from "@/lib/api/types";

const patientItems: readonly MenuItem[] = [
  { label: "Tổng quan", href: "/tai-khoan", icon: <House aria-hidden /> },
  { label: "Lịch của tôi", href: "/tai-khoan/lich-hen", icon: <Calendar aria-hidden /> },
  { label: "Hồ sơ người khám", href: "/tai-khoan/ho-so", icon: <Users aria-hidden /> },
  { label: "Thông báo", href: "/tai-khoan/thong-bao", icon: <Bell aria-hidden /> },
  { label: "Cài đặt tài khoản", href: "/tai-khoan/cai-dat", icon: <Settings aria-hidden /> },
];

export function AccountMenu({ me }: { me: Me }) {
  const logout = useLogout();
  const own = me.role === "patient" ? patientItems : [{ label: "Trang làm việc", href: me.home_path, icon: <House aria-hidden /> }];
  return (
    <DropdownMenu
      header={
        <>
          <p className="truncate font-semibold">{me.full_name}</p>
          <p className="truncate text-13 text-ink-muted">{me.role === "patient" ? me.email : roleLabels[me.role]}</p>
        </>
      }
      items={[
        ...own,
        {
          label: "Đăng xuất",
          icon: <LogOut aria-hidden />,
          tone: "danger",
          separated: true,
          onSelect: () => logout.mutate(undefined, { onError: toastError }),
        },
      ]}
      trigger={
        <button type="button" className="flex min-h-11 items-center gap-2 rounded-full px-1 text-sm sm:pr-2 font-medium transition-colors hover:bg-muted">
          <span className="sr-only">Tài khoản</span>
          <span className="relative">
            <Avatar name={me.full_name} />
            {me.unread_notifications > 0 && (
              <span className="absolute -top-0.5 -right-0.5 size-3 rounded-full border-2 border-surface bg-danger">
                <span className="sr-only">{me.unread_notifications} thông báo chưa đọc</span>
              </span>
            )}
          </span>
          <span className="max-w-40 truncate max-xl:sr-only">{me.full_name}</span>
          <ChevronDown aria-hidden className="hidden size-4 text-ink-muted sm:block" />
        </button>
      }
    />
  );
}
