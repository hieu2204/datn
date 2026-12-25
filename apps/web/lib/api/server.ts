import { cookies } from "next/headers";
import { createApiClient } from "./request";

/** Dùng trong Server Component và Route Handler: gọi thẳng API, chuyển tiếp cookie của người dùng. */
export const serverApi = createApiClient(process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8010", async () => {
  const cookie = (await cookies()).toString();
  return new Headers(cookie ? { Cookie: cookie } : undefined);
});

export { ApiError, isApiError } from "./error";
