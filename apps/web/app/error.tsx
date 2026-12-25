"use client";

import Link from "next/link";
import { useEffect } from "react";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/states";

export default function RouteError({ error, retry }: { error: unknown; retry: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);
  return (
    <main className="flex min-h-dvh items-center justify-center">
      <ErrorState
        error={error}
        title="Trang này chưa mở được"
        onRetry={retry}
        action={
          <Button asChild variant="ghost">
            <Link href="/">Về trang chủ</Link>
          </Button>
        }
      />
    </main>
  );
}
