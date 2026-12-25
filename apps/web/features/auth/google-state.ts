import { serverApi } from "@/lib/api/server";
import type { GoogleState } from "@/lib/api/types";

/** Đọc ở máy chủ để nút Google có sẵn khi trang hiện ra. API lỗi thì coi như chưa bật, vẫn đăng nhập cách khác được. */
export function readGoogleState(): Promise<GoogleState> {
  return serverApi.get("/auth/google", { signal: AbortSignal.timeout(3_000) }).catch(() => ({ enabled: false, signup: null }));
}
