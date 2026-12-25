import type { Metadata } from "next";
import { Queue } from "@/features/staff/queue";

export const metadata: Metadata = { title: "Hàng đợi" };

export default function Page() {
  return <Queue />;
}
