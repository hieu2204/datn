import { SearchX } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { PublicShell } from "@/components/layout/public-shell";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/states";

export const metadata: Metadata = { title: "Không tìm thấy trang" };

export default function NotFound() {
  return (
    <PublicShell>
      <h1 className="sr-only">Không tìm thấy trang</h1>
      <EmptyState
        icon={SearchX}
        className="py-24"
        title="Không tìm thấy trang"
        description="Đường dẫn có thể đã đổi hoặc gõ nhầm. Bạn có thể quay về trang chủ hoặc tìm bác sĩ."
        action={
          <>
            <Button asChild>
              <Link href="/">Về trang chủ</Link>
            </Button>
            <Button asChild variant="secondary">
              <Link href="/bac-si">Tìm bác sĩ</Link>
            </Button>
          </>
        }
      />
    </PublicShell>
  );
}
