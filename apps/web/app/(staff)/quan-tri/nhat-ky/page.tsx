import type { Metadata } from "next";
import { AuditLogs } from "@/features/admin/audit-logs";

export const metadata: Metadata = { title: "Nhật ký thao tác" };

export default function Page() {
  return <AuditLogs />;
}
