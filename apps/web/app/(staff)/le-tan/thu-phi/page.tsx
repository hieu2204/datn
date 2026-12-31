import type { Metadata } from "next";
import { Billing } from "@/features/staff/billing";

export const metadata: Metadata = { title: "Thu phí" };

export default function Page() {
  return <Billing />;
}
