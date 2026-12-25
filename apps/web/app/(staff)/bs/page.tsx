import type { Metadata } from "next";
import { DoctorToday } from "@/features/staff/doctor-today";

export const metadata: Metadata = { title: "Lịch khám hôm nay" };

export default function Page() {
  return <DoctorToday />;
}
