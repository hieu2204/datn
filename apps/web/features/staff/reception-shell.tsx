"use client";

import type { ReactNode } from "react";
import { StaffShell } from "@/components/layout/staff-shell";
import { useMe } from "@/lib/session";
import { useAttention } from "./queries";

/** Khung lễ tân, kèm số lịch cần xử lý trên menu ở mọi trang. */
export function ReceptionShell({ children }: { children: ReactNode }) {
  const { me } = useMe();
  const attention = useAttention({ enabled: me?.role === "receptionist" && !me.must_change_password });
  return (
    <StaffShell role="receptionist" counts={{ "/le-tan/can-xu-ly": attention.data?.items.length }}>
      {children}
    </StaffShell>
  );
}
