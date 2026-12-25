import type { Metadata } from "next";
import { AuthPage } from "@/features/auth/auth-page";
import { GoogleSignupForm } from "@/features/auth/google-signup-form";
import { readGoogleState } from "@/features/auth/google-state";
import { firstParam, type SearchParams } from "@/features/auth/search-params";

export const metadata: Metadata = { title: "Hoàn tất đăng ký" };

export default async function GoogleSignupPage({ searchParams }: { searchParams: SearchParams }) {
  const [{ signup }, params] = await Promise.all([readGoogleState(), searchParams]);
  return (
    <AuthPage title="Hoàn tất đăng ký" description="Còn một bước nữa để đặt lịch cho bạn và người thân.">
      <GoogleSignupForm signup={signup} next={firstParam(params.next)} />
    </AuthPage>
  );
}
