import type { ReactNode } from "react";
import { StaffShell } from "@/components/layout/staff-shell";
import { NoteGuard } from "@/features/staff/note-guard";

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <StaffShell role="doctor">
      <NoteGuard />
      {children}
    </StaffShell>
  );
}
