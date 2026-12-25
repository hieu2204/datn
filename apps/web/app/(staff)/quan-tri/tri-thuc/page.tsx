import type { Metadata } from "next";
import { Knowledge } from "@/features/admin/knowledge";

export const metadata: Metadata = { title: "Kho tri thức" };

export default function Page() {
  return <Knowledge />;
}
