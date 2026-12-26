"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import type { Me } from "@/lib/api/types";
import { safeNextPath, STAFF_PASSWORD, useMe } from "@/lib/session";

/** Về trang đang dở; nhân viên chỉ trong khu làm việc của vai trò mình. */
function landingPath(me: Me, next: string | null): string {
  if (me.must_change_password) return STAFF_PASSWORD;
  const path = safeNextPath(next, me.home_path);
  return me.role === "patient" || path.startsWith(`${me.home_path}/`) ? path : me.home_path;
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
