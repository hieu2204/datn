import type { Metadata } from "next";
import { CheckIn } from "@/features/staff/check-in";

export const metadata: Metadata = { title: "Check-in" };

export default function Page() {
  return <CheckIn />;
}
