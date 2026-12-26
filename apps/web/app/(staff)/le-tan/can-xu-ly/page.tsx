import type { Metadata } from "next";
import { Attention } from "@/features/staff/attention";

export const metadata: Metadata = { title: "Cần xử lý" };

export default function Page() {
  return <Attention />;
}
