"use client";

import { LockKeyhole } from "lucide-react";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/states";
import { LoginDialog, LoginForm } from "./login-dialog";
import { useMe } from "@/lib/session";

export function StaffNotice({ homePath }: { homePath: string }) {
  return (
    <ErrorState
      title="Trang này dành cho bệnh nhân"
      description="Bạn đang đăng nhập bằng tài khoản nhân viên. Lễ tân đặt lịch giúp bệnh nhân ở mục Đặt hộ."
      className="py-24"
      action={
        <Button asChild>
          <Link href={homePath}>Về trang làm việc</Link>
        </Button>
      }
    />
  );
}

/**
 * Gác trang cần tài khoản bệnh nhân mà không chuyển trang: khách thấy ô đăng nhập ngay tại chỗ,
 * hết phiên giữa chừng thì hộp đăng nhập hiện đè lên, nội dung bên dưới giữ nguyên.
 */
export function PatientGate({ children, title }: { children: ReactNode; title: string }) {
  const { me, isLoading, isError, error, refetch } = useMe();
  const [seen, setSeen] = useState(false);
  if (me?.role === "patient" && !seen) setSeen(true);

  if (isError) return <ErrorState error={error} onRetry={() => void refetch()} className="py-24" />;
  if (isLoading) {
    return (
      <LoadingRegion className="container-page flex flex-col gap-6 py-10">
        <Skeleton className="h-12 w-80 max-w-full" />
        <Skeleton className="h-96 rounded-md" />
      </LoadingRegion>
    );
  }
  if (me && me.role !== "patient") return <StaffNotice homePath={me.home_path} />;
  if (me || seen) {
    return (
      <>
        {children}
        <LoginDialog open={!me} onOpenChange={() => undefined} onSuccess={() => undefined} expired />
      </>
    );
  }
  return (
    <div className="container-page flex justify-center py-10 lg:py-16">
      <section aria-labelledby="gate-title" className="w-full max-w-md animate-pop-in rounded-lg border border-line bg-surface p-6 shadow-md sm:p-8">
        <span aria-hidden className="flex size-12 items-center justify-center rounded-md bg-primary-50 text-primary-600">
          <LockKeyhole className="size-6" strokeWidth={1.75} />
        </span>
        <h1 id="gate-title" className="mt-4 text-2xl font-bold">
          {title}
        </h1>
        <p className="mt-1 mb-6 text-sm text-ink-muted">Thông tin lịch hẹn chỉ hiện với chủ tài khoản. Hãy đăng nhập để xem.</p>
        <LoginForm onSuccess={() => undefined} />
      </section>
    </div>
  );
}
