import type { Metadata } from "next";
import { AccountShell } from "@/components/layout/account-shell";
import { ReviewPageView } from "@/features/account/review-form";

export const metadata: Metadata = { title: "Đánh giá buổi khám" };

export default async function ReviewPage({ params }: { params: Promise<{ ma: string }> }) {
  const { ma } = await params;
  return (
    <AccountShell>
      <ReviewPageView code={decodeURIComponent(ma)} />
    </AccountShell>
  );
}
