import { Calendar } from "lucide-react";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { AccountShell } from "@/components/layout/account-shell";
import { AuthShell } from "@/components/layout/auth-shell";
import { PageHeader } from "@/components/layout/page-header";
import { PublicShell } from "@/components/layout/public-shell";
import { StaffShell } from "@/components/layout/staff-shell";
import { AppointmentCard } from "@/components/domain/appointment";
import { StatCard } from "@/components/domain/stat-card";
import { TableDemo } from "../../demos";
import { appointment } from "../../samples";
import { LoginPreview, PreviewSession } from "./previews";

export const metadata: Metadata = { title: "Khung trang" };

/** Xem các khung cần đăng nhập với tài khoản mẫu trong bộ nhớ, không gọi API. */
export default async function ShellPreviewPage({ params }: { params: Promise<{ loai: string }> }) {
  const { loai } = await params;
  switch (loai) {
    case "auth":
      return (
        <AuthShell
          title="Đăng nhập"
          description="Chào mừng trở lại. Đăng nhập để xem và quản lý lịch hẹn."
          highlight="4,7 từ 2.696 lượt đánh giá · 37 bác sĩ · 15 chuyên khoa (dữ liệu minh họa)"
        >
          <LoginPreview />
        </AuthShell>
      );
    case "patient":
      return (
        <PreviewSession role="patient">
          <PublicShell>
            <AccountShell>
              <PageHeader title="Lịch của tôi" icon={Calendar} className="mb-5" />
              <AppointmentCard appointment={appointment} as="h2" />
            </AccountShell>
          </PublicShell>
        </PreviewSession>
      );
    case "receptionist":
    case "doctor":
    case "admin":
      return (
        <PreviewSession role={loai}>
          <StaffShell role={loai}>
            <PageHeader title="Tiếp nhận hôm nay" icon={Calendar} tone="teal" description="Thứ Ba, 15/12/2026 · Dữ liệu minh họa" />
            <div className="my-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard emphasis label="Tổng lịch hôm nay" value={42} hint="18 web · 15 trợ lý AI · 9 tại quầy" />
              <StatCard label="Đã đến" value={18} hint="Đã check-in" />
              <StatCard label="Đang chờ" value={20} hint="Chưa tới giờ hoặc chưa đến" />
              <StatCard label="Vắng mặt" value={4} hint="Quá 30 phút chưa check-in" />
            </div>
            <TableDemo />
          </StaffShell>
        </PreviewSession>
      );
    default:
      notFound();
  }
}
