import type { Metadata } from "next";
import { AiLogs } from "@/features/admin/ai-logs";

export const metadata: Metadata = { title: "Log trợ lý AI" };

export default function Page() {
  return <AiLogs />;
}
