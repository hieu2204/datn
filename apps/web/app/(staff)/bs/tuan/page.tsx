import type { Metadata } from "next";
import { DoctorWeek } from "@/features/staff/doctor-week";

export const metadata: Metadata = { title: "Lịch tuần" };

export default function Page() {
  return <DoctorWeek />;
}
