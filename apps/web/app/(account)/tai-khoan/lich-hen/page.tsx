import type { Metadata } from "next";
import { AccountShell } from "@/components/layout/account-shell";
import { AppointmentList } from "@/features/account/appointment-list";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Lịch của tôi" };

export default function AppointmentsPage() {
  return (
    <AccountShell sidebar={false}>
      <AppointmentList />
    </AccountShell>
  );
}
