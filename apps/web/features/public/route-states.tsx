"use client";

import { SearchX } from "lucide-react";
import Link from "next/link";
import { useEffect } from "react";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorState } from "@/components/ui/states";

/** Nội dung 404 nằm trong khung trang có sẵn. */
export function MissingPage() {
  return (
    <>
      <h1 className="sr-only">Không tìm thấy trang</h1>
      <EmptyState
        icon={SearchX}
        className="py-24"
        title="Không tìm thấy nội dung này"
        description="Đường dẫn có thể đã đổi hoặc gõ nhầm. Bạn có thể tìm bác sĩ hoặc xem danh sách chuyên khoa."
        action={
          <>
            <Button asChild>
              <Link href="/bac-si">Tìm bác sĩ</Link>
            </Button>
            <Button asChild variant="secondary">
              <Link href="/chuyen-khoa">Xem chuyên khoa</Link>
            </Button>
          </>
        }
      />
    </>
  );
}

/** Lỗi bất ngờ khi dựng trang, giữ nguyên đầu trang và chân trang. */
export function CrashedPage({ error, retry }: { error: unknown; retry: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);
  return <ErrorState error={error} title="Trang này chưa mở được" onRetry={retry} className="py-24" />;
}
