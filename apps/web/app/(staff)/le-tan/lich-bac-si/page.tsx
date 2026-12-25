import type { Metadata } from "next";
import { DoctorsSchedule } from "@/features/staff/doctors-schedule";

export const metadata: Metadata = { title: "Lịch bác sĩ" };

export default function Page() {
  return <DoctorsSchedule />;
}
