import type { Metadata } from "next";
import { AccountShell } from "@/components/layout/account-shell";
import { Overview } from "@/features/account/overview";

export const metadata: Metadata = { title: "Tổng quan tài khoản" };

export default function AccountPage() {
  return (
    <AccountShell>
      <Overview />
    </AccountShell>
  );
}
