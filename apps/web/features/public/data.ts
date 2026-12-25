import { notFound } from "next/navigation";
import { cache } from "react";
import { isApiError } from "@/lib/api/error";
import { serverApi } from "@/lib/api/server";
import { errorMessage } from "@/lib/errors";

/* Tải dữ liệu danh mục ở máy chủ. Không import tệp này từ component phía trình duyệt. */

export type Loaded<T> = { data: T; error?: undefined } | { data?: undefined; error: string };

/** Lỗi API thành câu chữ để trang hiện nút Thử lại tại chỗ; không tìm thấy thì chuyển sang trang 404. */
export async function load<T>(request: Promise<T>): Promise<Loaded<T>> {
  try {
    return { data: await request };
  } catch (error) {
    if (isApiError(error, "NOT_FOUND")) notFound();
    if (!isApiError(error)) throw error;
    return { error: errorMessage(error) };
  }
}

// cache(): nhiều khối trong cùng một lượt dựng trang chỉ gọi API một lần.
export const loadHospital = cache(() => load(serverApi.get("/hospital")));
export const loadDepartments = cache(() => load(serverApi.get("/departments")));
export const loadDepartment = cache((id: string) => load(serverApi.get("/departments/{department_id}", { params: { department_id: id } })));
export const loadDoctor = cache((id: string) => load(serverApi.get("/doctors/{doctor_id}", { params: { doctor_id: id } })));
export const loadArticle = cache((slug: string) => load(serverApi.get("/articles/{slug}", { params: { slug } })));
