import type { Metadata } from "next";
import { AuthPage } from "@/features/auth/auth-page";
import { readGoogleState } from "@/features/auth/google-state";
import { LoginForm } from "@/features/auth/login-form";
import { firstParam, type SearchParams } from "@/features/auth/search-params";

export const metadata: Metadata = { title: "Đăng nhập" };

export default async function LoginPage({ searchParams }: { searchParams: SearchParams }) {
  const [google, params] = await Promise.all([readGoogleState(), searchParams]);
  return (
    <AuthPage title="Đăng nhập" description="Chào mừng trở lại. Đăng nhập để xem và quản lý lịch hẹn.">
      <LoginForm next={firstParam(params.next)} googleEnabled={google.enabled} googleError={firstParam(params.google)} />
    </AuthPage>
  );
}
