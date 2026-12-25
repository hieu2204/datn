import type { Metadata } from "next";
import { AccountShell } from "@/components/layout/account-shell";
import { AccountSettings } from "@/features/account/settings";

export const metadata: Metadata = { title: "Cài đặt tài khoản" };

export default function SettingsPage() {
  return (
    <AccountShell>
      <AccountSettings />
    </AccountShell>
  );
}
