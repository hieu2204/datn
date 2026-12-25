import type { Metadata } from "next";
import type { ReactNode } from "react";
import { PublicShell } from "@/components/layout/public-shell";

export const metadata: Metadata = { title: { default: "Tài khoản", template: "%s · Bệnh viện An Tâm" } };

export default function AccountLayout({ children }: { children: ReactNode }) {
  return <PublicShell>{children}</PublicShell>;
}
