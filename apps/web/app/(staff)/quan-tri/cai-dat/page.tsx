import type { Metadata } from "next";
import { Settings } from "@/features/admin/settings";

export const metadata: Metadata = { title: "Cài đặt hệ thống" };

export default function Page() {
  return <Settings />;
}
