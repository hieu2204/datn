import type { Metadata } from "next";
import { Accounts } from "@/features/admin/accounts";

export const metadata: Metadata = { title: "Tài khoản" };

export default function Page() {
  return <Accounts />;
}
