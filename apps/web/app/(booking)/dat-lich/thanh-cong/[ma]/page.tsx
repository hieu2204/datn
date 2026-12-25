import type { Metadata } from "next";
import { PublicShell } from "@/components/layout/public-shell";
import { BookingSuccess } from "@/features/booking/booking-success";

export const metadata: Metadata = { title: "Đặt lịch thành công" };

export default async function BookingSuccessPage({ params }: { params: Promise<{ ma: string }> }) {
  const { ma } = await params;
  return (
    <PublicShell fab={false}>
      <BookingSuccess code={decodeURIComponent(ma)} />
    </PublicShell>
  );
}
