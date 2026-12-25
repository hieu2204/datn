import type { Metadata } from "next";
import { AccountShell } from "@/components/layout/account-shell";
import { NotificationCenter } from "@/features/account/notifications";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Thông báo" };

export default function NotificationsPage() {
  return (
    <AccountShell>
      <NotificationCenter />
    </AccountShell>
  );
}
