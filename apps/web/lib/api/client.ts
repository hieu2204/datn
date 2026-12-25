import { buildUrl, createApiClient } from "./request";

/** Dùng ở trình duyệt. Trong Server Component dùng `serverApi` của `@/lib/api/server`. */
export const api = createApiClient("");

/** Địa chỉ để đặt vào thẻ <a>, ví dụ tải `/me/export`. */
export const apiUrl = (path: string) => buildUrl("", path);

export { ApiError, isApiError } from "./error";
export type { ApiPath, ApiResponse } from "./request";
