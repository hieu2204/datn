import type { Metadata } from "next";
import { PublicShell } from "@/components/layout/public-shell";
import { Reschedule } from "@/features/booking/reschedule";

export const metadata: Metadata = { title: "Đổi lịch khám" };

export default async function ReschedulePage({ params }: { params: Promise<{ ma: string }> }) {
  const { ma } = await params;
  return (
    <PublicShell footer={false} fab={false} tabBar={false}>
      <Reschedule code={decodeURIComponent(ma)} />
    </PublicShell>
  );
}
