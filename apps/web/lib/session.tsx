"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useSyncExternalStore } from "react";
import { api } from "@/lib/api/client";
import type { Me, Role } from "@/lib/api/types";

export const ME_KEY = ["me"] as const;

const neverChanges = () => () => undefined;

/**
 * Người dùng hiện tại. `me` là undefined khi đang tải, null khi là khách.
 * Coi là đang tải tới khi khối gọi hydrate xong: đầu trang có thể đã có `me` trước đó, dùng ngay thì lệch HTML máy chủ.
 */
export function useMe() {
  const hydrated = useSyncExternalStore(neverChanges, () => true, () => false);
  const query = useQuery({
    queryKey: ME_KEY,
    queryFn: ({ signal }) => api.get("/me", { signal }),
    staleTime: 60_000,
  });
  return {
    me: hydrated ? query.data?.me : undefined,
    isLoading: !hydrated || query.isPending,
    // Lần làm mới nền bị lỗi thì vẫn giữ dữ liệu cũ, không coi là lỗi cả trang.
    isError: hydrated && query.isLoadingError,
    error: query.error,
    refetch: query.refetch,
  };
}

/** Sau đăng nhập, xác thực OTP hoặc sửa hồ sơ: xóa dữ liệu của người cũ rồi ghi `me` mới. */
export function useSetMe() {
  const client = useQueryClient();
  return (me: Me) => {
    const previous = client.getQueryData<{ me: Me | null }>(ME_KEY)?.me;
    if (previous?.id !== me.id) client.removeQueries({ predicate: ({ queryKey }) => queryKey[0] !== ME_KEY[0] });
    client.setQueryData(ME_KEY, (old: object | undefined) => ({ ...old, me }));
  };
}

export function useLogout() {
  return useMutation({
    mutationFn: () => api.post("/auth/logout"),
    // Tải lại hẳn trang để không còn dữ liệu sức khỏe nào trong bộ nhớ trình duyệt.
    onSuccess: () => {
      // eslint-disable-next-line @next/next/no-location-assign-relative-destination -- cố ý tải lại cả trang
      window.location.assign("/");
    },
  });
}

/** Chỉ nhận đường dẫn nội bộ cho `?next=`, chặn chuyển hướng ra trang ngoài. */
export function safeNextPath(next: string | null | undefined, fallback: string): string {
  if (!next || !next.startsWith("/") || /^\/[/\\]/.test(next) || /[\u0000-\u001f\\]/.test(next)) return fallback;
  return next;
}

export function loginPath(next: string): string {
  return `/dang-nhap?next=${encodeURIComponent(next)}`;
}

/** Bộ gác của các khung cần đăng nhập. Quyền thật do API kiểm, đây chỉ để điều hướng. */
export function useRequireRole(...roles: Role[]) {
  const session = useMe();
  const router = useRouter();
  const pathname = usePathname();
  const isGuest = session.me === null;
  useEffect(() => {
    if (isGuest) router.replace(loginPath(pathname + window.location.search));
  }, [isGuest, pathname, router]);
  const allowed = session.me ? roles.includes(session.me.role) : false;
  return { ...session, allowed, forbidden: Boolean(session.me) && !allowed };
}
