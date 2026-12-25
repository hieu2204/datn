import type { Metadata } from "next";
import { Overview } from "@/features/admin/overview";

export const metadata: Metadata = { title: "Tổng quan" };

export default function Page() {
  return <Overview />;
}
