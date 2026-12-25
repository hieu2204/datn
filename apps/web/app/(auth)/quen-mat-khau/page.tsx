import type { Metadata } from "next";
import { AuthPage } from "@/features/auth/auth-page";
import { ForgotPasswordForm } from "@/features/auth/password-forms";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Quên mật khẩu" };

export default function ForgotPasswordPage() {
  return (
    <AuthPage title="Quên mật khẩu" description="Nhập email đã đăng ký. Chúng tôi gửi mã 6 số để bạn đặt mật khẩu mới.">
      <ForgotPasswordForm />
    </AuthPage>
  );
}
