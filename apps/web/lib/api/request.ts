import type { paths } from "./schema";
import { syncServerClockFrom } from "../server-clock";
import { errorFromFetch, errorFromResponse } from "./error";
import { markIdle } from "./idle";

/*
  Client có kiểu suy ra từ openapi.json: sai đường dẫn, thiếu tham số hay sai thân đều là lỗi tsc.
  Đường dẫn viết như trong hợp đồng, không có tiền tố /api/v1, ví dụ "/doctors/{doctor_id}".
*/
export const API_PREFIX = "/api/v1";
const TIMEOUT_MS = 20_000;

type Method = "get" | "post" | "put" | "patch" | "delete";

export type ApiPath<M extends Method> = {
  [P in keyof paths]: P extends `${typeof API_PREFIX}${infer Rest}`
    ? paths[P] extends Record<M, { responses: unknown }>
      ? Rest
      : never
    : never;
}[keyof paths];

type Operation<M extends Method, P extends string> = `${typeof API_PREFIX}${P}` extends keyof paths
  ? paths[`${typeof API_PREFIX}${P}`] extends Record<M, infer O>
    ? O
    : never
  : never;

type JsonContent<T> = T extends { content: { "application/json": infer Body } } ? Body : undefined;

type SuccessBody<O> = O extends { responses: infer R }
  ? { [S in keyof R]: S extends 200 | 201 | 202 | 204 ? JsonContent<R[S]> : never }[keyof R]
  : never;

type PathParams<O> = O extends { parameters: { path: infer P extends object } } ? { params: P } : { params?: never };
type Query<O> = O extends { parameters: { query?: infer Q } }
  ? [NonNullable<Q>] extends [never]
    ? { query?: never }
    : { query?: NonNullable<Q> }
  : { query?: never };
type Body<O> = O extends { requestBody: { content: { "application/json": infer B } } }
  ? { body: B }
  : O extends { requestBody?: { content: { "application/json": infer B } } }
    ? { body?: B }
    : { body?: never };

export type RequestOptions<O> = PathParams<O> & Query<O> & Body<O> & { signal?: AbortSignal };

/** Kiểu thân trả về của một endpoint: `ApiResponse<"get", "/doctors/{doctor_id}">`. */
export type ApiResponse<M extends Method, P extends ApiPath<M>> = SuccessBody<Operation<M, P>>;

// Chỉ bắt buộc tham số thứ hai khi endpoint có trường bắt buộc.
type Args<O> = object extends RequestOptions<O> ? [options?: RequestOptions<O>] : [options: RequestOptions<O>];

type Call<M extends Method> = <P extends ApiPath<M>>(
  path: P,
  ...args: Args<Operation<M, P>>
) => Promise<SuccessBody<Operation<M, P>>>;

export interface ApiClient {
  get: Call<"get">;
  post: Call<"post">;
  put: Call<"put">;
  patch: Call<"patch">;
  del: Call<"delete">;
}

interface LooseOptions {
  params?: Record<string, string | number>;
  query?: Record<string, unknown>;
  body?: unknown;
  signal?: AbortSignal;
}

export function buildUrl(baseUrl: string, path: string, { params = {}, query = {} }: LooseOptions = {}): string {
  const filled = path.replace(/\{(\w+)\}/g, (_, name: string) => {
    const value = params[name];
    if (value === undefined) throw new Error(`Thiếu tham số đường dẫn ${name} của ${path}`);
    return encodeURIComponent(String(value));
  });
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    for (const item of Array.isArray(value) ? value : [value]) {
      if (item !== undefined && item !== null && item !== "") search.append(key, String(item));
    }
  }
  const queryString = search.toString();
  return `${baseUrl}${API_PREFIX}${filled}${queryString ? `?${queryString}` : ""}`;
}

export function createApiClient(baseUrl: string, extraHeaders?: () => Promise<HeadersInit>): ApiClient {
  async function request(method: Method, path: string, options: LooseOptions = {}): Promise<unknown> {
    const headers = new Headers(await extraHeaders?.());
    headers.set("Accept", "application/json");
    if (options.body !== undefined) headers.set("Content-Type", "application/json");
    markIdle(headers);

    const timeout = AbortSignal.timeout(TIMEOUT_MS);
    try {
      const response = await fetch(buildUrl(baseUrl, path, options), {
        method: method.toUpperCase(),
        headers,
        body: options.body === undefined ? undefined : JSON.stringify(options.body),
        signal: options.signal ? AbortSignal.any([options.signal, timeout]) : timeout,
        credentials: "same-origin",
        cache: "no-store",
      }).catch((cause: unknown) => {
        throw errorFromFetch(cause, options.signal);
      });
      if (!response.ok) throw await errorFromResponse(response);
      if (response.status === 204) return undefined;
      const payload: unknown = await response.json();
      syncServerClockFrom(payload);
      return payload;
    } catch (cause) {
      // Đứt giữa lúc đọc thân cũng là lỗi mạng, không phải lỗi lập trình.
      if (cause instanceof TypeError || cause instanceof DOMException) throw errorFromFetch(cause, options.signal);
      throw cause;
    }
  }

  const bind = (method: Method) => (path: string, options?: LooseOptions) => request(method, path, options);
  // Phần chạy không biết kiểu từng endpoint; kiểu do ApiClient đảm nhận.
  return {
    get: bind("get"),
    post: bind("post"),
    put: bind("put"),
    patch: bind("patch"),
    del: bind("delete"),
  } as unknown as ApiClient;
}
