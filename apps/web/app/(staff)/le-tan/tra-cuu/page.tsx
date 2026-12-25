import type { Metadata } from "next";
import { PatientLookup } from "@/features/staff/patient-lookup";

export const metadata: Metadata = { title: "Tra cứu bệnh nhân" };

export default async function Page({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const { bn } = await searchParams;
  return <PatientLookup patientId={typeof bn === "string" && bn ? bn : null} />;
}
