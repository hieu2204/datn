import type { Metadata } from "next";
import { AuthShell } from "@/components/layout/auth-shell";
import { firstParam, type SearchParams } from "@/features/auth/search-params";
import { StaffLoginForm } from "@/features/auth/staff-login-form";

export const metadata: Metadata = { title: "Đăng nhập nhân viên", robots: { index: false, follow: false } };

export default async function StaffLoginPage({ searchParams }: { searchParams: SearchParams }) {
  return (
    <AuthShell audience="staff" title="Đăng nhập nhân viên" description="Dành cho lễ tân, bác sĩ và quản trị viên.">
      <StaffLoginForm next={firstParam((await searchParams).next)} />
    </AuthShell>
  );
}
