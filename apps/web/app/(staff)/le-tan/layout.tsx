import type { ReactNode } from "react";
import { ReceptionShell } from "@/features/staff/reception-shell";

export default function Layout({ children }: { children: ReactNode }) {
  return <ReceptionShell>{children}</ReceptionShell>;
}
