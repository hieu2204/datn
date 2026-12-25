"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import type { Me } from "@/lib/api/types";
import { safeNextPath, useMe } from "@/lib/session";

/** Bệnh nhân về trang đang dở; nhân viên luôn về trang làm việc theo vai trò. */
function landingPath(me: Me, next: string | null): string {
  return me.role === "patient" ? safeNextPath(next, me.home_path) : me.home_path;
}

/** Chuyển trang ngay khi có người dùng: vừa đăng nhập xong hoặc đã đăng nhập từ trước. */
export function useLeaveWhenSignedIn(next: string | null) {
  const { me } = useMe();
  const router = useRouter();
  useEffect(() => {
    if (me) router.replace(landingPath(me, next));
  }, [me, next, router]);
  return Boolean(me);
}
