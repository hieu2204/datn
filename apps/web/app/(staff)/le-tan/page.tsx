import type { Metadata } from "next";
import { ReceptionToday } from "@/features/staff/reception-today";

export const metadata: Metadata = { title: "Tiếp nhận hôm nay" };

export default function Page() {
  return <ReceptionToday />;
}
