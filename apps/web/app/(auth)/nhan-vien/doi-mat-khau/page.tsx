import type { Metadata } from "next";
import { AuthShell } from "@/components/layout/auth-shell";
import { StaffPassword } from "@/features/auth/staff-password";

export const metadata: Metadata = { title: "Đổi mật khẩu", robots: { index: false, follow: false } };

export default function StaffPasswordPage() {
  return (
    <AuthShell audience="staff" homeLink={false} title="Đổi mật khẩu" description="Mật khẩu mới dùng cho lần đăng nhập sau. Các thiết bị khác sẽ bị đăng xuất.">
      <StaffPassword />
    </AuthShell>
  );
}
