import type { Metadata } from "next";
import { AiLogs } from "@/features/admin/ai-logs";

export const metadata: Metadata = { title: "Nhật ký trợ lý AI" };

export default function Page() {
  return <AiLogs />;
}
