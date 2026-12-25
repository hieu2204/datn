import type { Metadata } from "next";
import { MissingPage } from "@/features/public/route-states";

export const metadata: Metadata = { title: "Không tìm thấy trang" };

export default function NotFound() {
  return <MissingPage />;
}
