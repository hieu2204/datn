import type { Metadata } from "next";
import { Doctors } from "@/features/admin/doctors";

export const metadata: Metadata = { title: "Bác sĩ và lịch làm việc" };

export default function Page() {
  return <Doctors />;
}
