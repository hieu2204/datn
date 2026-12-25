import type { Metadata } from "next";
import { AccountShell } from "@/components/layout/account-shell";
import { AppointmentDetailView } from "@/features/account/appointment-detail";

export const metadata: Metadata = { title: "Chi tiết lịch hẹn" };

export default async function AppointmentPage({ params }: { params: Promise<{ ma: string }> }) {
  const { ma } = await params;
  return (
    <AccountShell>
      <AppointmentDetailView code={decodeURIComponent(ma)} />
    </AccountShell>
  );
}
