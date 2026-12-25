import type { Metadata } from "next";
import { AuthPage } from "@/features/auth/auth-page";
import { ResetPasswordForm } from "@/features/auth/password-forms";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Đặt lại mật khẩu" };

export default function ResetPasswordPage() {
  return (
    <AuthPage title="Đặt mật khẩu mới" description="Chọn mật khẩu khác với mật khẩu cũ của bạn.">
      <ResetPasswordForm />
    </AuthPage>
  );
}
