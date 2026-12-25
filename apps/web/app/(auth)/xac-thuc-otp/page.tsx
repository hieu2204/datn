import type { Metadata } from "next";
import { AuthPage } from "@/features/auth/auth-page";
import { OtpForm } from "@/features/auth/otp-form";
import { firstParam, type SearchParams } from "@/features/auth/search-params";

export const metadata: Metadata = { title: "Nhập mã xác thực" };

export default async function OtpPage({ searchParams }: { searchParams: SearchParams }) {
  const params = await searchParams;
  return (
    <AuthPage title="Nhập mã xác thực" description="Mã dùng một lần để xác nhận email là của bạn.">
      <OtpForm purposeSlug={firstParam(params["muc-dich"])} next={firstParam(params.next)} />
    </AuthPage>
  );
}
