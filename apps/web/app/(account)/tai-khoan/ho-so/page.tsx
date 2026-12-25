import type { Metadata } from "next";
import { AccountShell } from "@/components/layout/account-shell";
import { Profiles } from "@/features/account/profiles";

export const metadata: Metadata = { title: "Hồ sơ người khám" };

export default function ProfilesPage() {
  return (
    <AccountShell>
      <Profiles />
    </AccountShell>
  );
}
