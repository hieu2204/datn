import type { Metadata } from "next";
import { AuthPage } from "@/features/auth/auth-page";
import { RegisterForm } from "@/features/auth/register-form";
import { firstParam, type SearchParams } from "@/features/auth/search-params";

export const metadata: Metadata = { title: "Đăng ký" };

export default async function RegisterPage({ searchParams }: { searchParams: SearchParams }) {
  const next = firstParam((await searchParams).next);
  return (
    <AuthPage title="Tạo tài khoản" description="Một tài khoản để đặt lịch cho bạn và người thân. Miễn phí.">
      <RegisterForm next={next} />
    </AuthPage>
  );
}
