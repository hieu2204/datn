/** Lỗi chuẩn của API (hợp đồng mục 6), cộng ba mã do phía web đặt khi không nhận được thân lỗi. */
export type ClientErrorCode = "API_UNREACHABLE" | "TIMEOUT" | "STREAM_INTERRUPTED";

export class ApiError extends Error {
  readonly code: string;
  readonly details: Record<string, unknown>;
  /** 0 khi yêu cầu chưa tới được máy chủ. */
  readonly status: number;

  constructor(code: string, message: string, status: number, details: Record<string, unknown> = {}) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
    this.details = details;
  }
}

export function isApiError(error: unknown, ...codes: string[]): error is ApiError {
  return error instanceof ApiError && (codes.length === 0 || codes.includes(error.code));
}

/** Đọc thân lỗi JSON; không phải JSON (proxy trả trang lỗi) thì coi như không tới được API. */
export async function errorFromResponse(response: Response): Promise<ApiError> {
  const body: unknown = await response.json().catch(() => null);
  if (typeof body === "object" && body !== null && "code" in body && typeof body.code === "string") {
    const { message, details } = body as { message?: unknown; details?: unknown };
    return new ApiError(
      body.code,
      typeof message === "string" ? message : "",
      response.status,
      typeof details === "object" && details !== null ? (details as Record<string, unknown>) : {},
    );
  }
  return new ApiError(response.status >= 500 ? "API_UNREACHABLE" : "INTERNAL", "", response.status);
}

/** Chuyển lỗi của fetch thành ApiError; yêu cầu do người gọi hủy thì ném lại nguyên trạng. */
export function errorFromFetch(cause: unknown, signal?: AbortSignal): unknown {
  if (signal?.aborted) return cause;
  const timedOut = cause instanceof DOMException && cause.name === "TimeoutError";
  return new ApiError(timedOut ? "TIMEOUT" : "API_UNREACHABLE", "", 0);
}
