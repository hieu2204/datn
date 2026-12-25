import type { Metadata } from "next";
import { Reviews } from "@/features/admin/reviews";

export const metadata: Metadata = { title: "Kiểm duyệt đánh giá" };

export default function Page() {
  return <Reviews />;
}
