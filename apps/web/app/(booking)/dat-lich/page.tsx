import type { Metadata } from "next";
import { Suspense } from "react";
import { PublicShell } from "@/components/layout/public-shell";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { BookingFlow } from "@/features/booking/booking-flow";

export const metadata: Metadata = { title: "Đặt lịch khám" };

export default function BookingPage() {
  return (
    <PublicShell footer={false} fab={false} tabBar={false}>
      <Suspense
        fallback={
          <LoadingRegion className="container-page flex flex-col gap-6 py-10">
            <Skeleton className="h-12 w-96 max-w-full" />
            <Skeleton className="h-[34rem] rounded-lg" />
          </LoadingRegion>
        }
      >
        <BookingFlow />
      </Suspense>
    </PublicShell>
  );
}
