import type { Metadata } from "next";
import { LinkRequests } from "@/features/admin/link-requests";

export const metadata: Metadata = { title: "Duyệt nối hồ sơ" };

export default function Page() {
  return <LinkRequests />;
}
