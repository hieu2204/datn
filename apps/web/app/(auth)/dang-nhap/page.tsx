import type { Metadata } from "next";
import { AuthPage } from "@/features/auth/auth-page";
import { LoginForm } from "@/features/auth/login-form";
import { firstParam, type SearchParams } from "@/features/auth/search-params";

export const metadata: Metadata = { title: "Đăng nhập" };

export default async function LoginPage({ searchParams }: { searchParams: SearchParams }) {
  const next = firstParam((await searchParams).next);
  return (
    <AuthPage title="Đăng nhập" description="Chào mừng trở lại. Đăng nhập để xem và quản lý lịch hẹn.">
      <LoginForm next={next} />
    </AuthPage>
  );
}
