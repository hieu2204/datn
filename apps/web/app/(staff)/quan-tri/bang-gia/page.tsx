import type { Metadata } from "next";
import { Prices } from "@/features/admin/prices";

export const metadata: Metadata = { title: "Bảng giá dịch vụ" };

export default function Page() {
  return <Prices />;
}
