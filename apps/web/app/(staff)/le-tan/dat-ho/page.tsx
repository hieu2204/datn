import type { Metadata } from "next";
import { CounterBooking } from "@/features/staff/counter-booking";

export const metadata: Metadata = { title: "Đặt lịch hộ" };

type Search = Record<string, string | string[] | undefined>;

const text = (value: string | string[] | undefined) => (typeof value === "string" && value ? value : null);

export default async function Page({ searchParams }: { searchParams: Promise<Search> }) {
  const search = await searchParams;
  const start = text(search.gio);
  return <CounterBooking patientId={text(search.bn)} doctorId={text(search["bac-si"])} startsAt={start && !Number.isNaN(Date.parse(start)) ? start : null} />;
}
