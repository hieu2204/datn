"use client";

import { usePathname, useSearchParams } from "next/navigation";
import { useCallback, useEffect } from "react";
import { lastPageIfPast, type Paged } from "./pages";

type Changes = Record<string, string | readonly string[] | null | undefined>;

/**
 * Bộ lọc nằm trên URL. Ghi bằng History API: Next cập nhật useSearchParams mà không dựng lại trang ở máy chủ.
 * `replace` dùng khi gõ chữ, để nút Quay lại không phải lùi từng ký tự.
 */
export function useUrlParams() {
  const params = useSearchParams();
  const pathname = usePathname();
  const setParams = useCallback(
    (changes: Changes, { replace = false } = {}) => {
      const next = new URLSearchParams(window.location.search);
      for (const [key, value] of Object.entries(changes)) {
        next.delete(key);
        for (const item of typeof value === "string" ? [value] : (value ?? [])) if (item) next.append(key, item);
      }
      const query = next.toString();
      window.history[replace ? "replaceState" : "pushState"](null, "", query ? `${pathname}?${query}` : pathname);
    },
    [pathname],
  );
  return [params, setParams] as const;
}

/** Đưa URL về trang cuối khi đang đứng ở trang đã trống. */
export function useStayInPages(data: Paged | undefined, setParams: ReturnType<typeof useUrlParams>[1]) {
  const target = data ? lastPageIfPast(data) : null;
  useEffect(() => {
    if (target !== null) setParams({ trang: target === 1 ? null : String(target) }, { replace: true });
  }, [target, setParams]);
}
