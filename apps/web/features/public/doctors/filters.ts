import type { ApiPath } from "@/lib/api/request";
import type { paths } from "@/lib/api/schema";
import type { DoctorCard } from "@/lib/api/types";

/* Bộ lọc bác sĩ: đọc từ URL, đổi thành query của API. Dùng chung cho máy chủ (tải trước) và trình duyệt. */

type DoctorsPath = Extract<ApiPath<"get">, "/doctors">;
export type DoctorsQuery = NonNullable<paths[`/api/v1${DoctorsPath}`]["get"]["parameters"]["query"]>;
type Option<T> = { value: T; label: string };

export const PAGE_SIZE = 10;

export const titleOptions: Option<NonNullable<DoctorsQuery["title_group"]>[number]>[] = [
  { value: "gs", label: "Giáo sư, Phó giáo sư" },
  { value: "ts", label: "Tiến sĩ" },
  { value: "ths", label: "Thạc sĩ" },
  { value: "ck", label: "Bác sĩ chuyên khoa I, II" },
  { value: "bs", label: "Bác sĩ" },
];
export const genderOptions: Option<DoctorCard["gender"]>[] = [
  { value: "male", label: "Nam" },
  { value: "female", label: "Nữ" },
];
export const feeOptions: Option<NonNullable<DoctorsQuery["fee_band"]>[number]>[] = [
  { value: "lt250", label: "Dưới 250.000đ" },
  { value: "250to400", label: "250.000đ – 400.000đ" },
  { value: "gt400", label: "Trên 400.000đ" },
];
export const sessionOptions: Option<NonNullable<DoctorsQuery["session"]>>[] = [
  { value: "morning", label: "Sáng" },
  { value: "afternoon", label: "Chiều" },
];
export const sortOptions: Option<NonNullable<DoctorsQuery["sort"]>>[] = [
  { value: "earliest", label: "Giờ trống sớm nhất" },
  { value: "rating", label: "Đánh giá cao nhất" },
  { value: "experience", label: "Kinh nghiệm nhiều nhất" },
  { value: "fee_asc", label: "Phí khám thấp nhất" },
];

/** Tên tham số trên URL. */
export const PARAM = {
  department: "khoa",
  text: "q",
  date: "ngay",
  session: "buoi",
  title: "hoc-vi",
  gender: "gioi-tinh",
  fee: "phi",
  bhyt: "bhyt",
  sort: "sap-xep",
  page: "trang",
} as const;

export const FILTER_PARAMS = [PARAM.department, PARAM.text, PARAM.date, PARAM.session, PARAM.title, PARAM.gender, PARAM.fee, PARAM.bhyt];

function known<T extends string>(options: readonly Option<T>[], values: readonly string[]): T[] {
  return options.filter(({ value }) => values.includes(value)).map(({ value }) => value);
}

const isDate = (value: string | null): value is string => value !== null && /^\d{4}-\d{2}-\d{2}$/.test(value) && !Number.isNaN(Date.parse(value));

/** Giá trị lạ trên URL bị bỏ qua thay vì gửi lên API rồi báo lỗi. */
export function parseFilters(params: Pick<URLSearchParams, "get" | "getAll">) {
  const date = params.get(PARAM.date);
  const page = Number(params.get(PARAM.page));
  return {
    text: (params.get(PARAM.text) ?? "").slice(0, 100),
    departmentId: params.get(PARAM.department),
    date: isDate(date) ? date : null,
    // Buổi chỉ có nghĩa khi đã chọn ngày.
    session: isDate(date) ? (known(sessionOptions, params.getAll(PARAM.session))[0] ?? null) : null,
    titles: known(titleOptions, params.getAll(PARAM.title)),
    genders: known(genderOptions, params.getAll(PARAM.gender)),
    fees: known(feeOptions, params.getAll(PARAM.fee)),
    bhyt: params.get(PARAM.bhyt) === "1",
    sort: known(sortOptions, params.getAll(PARAM.sort))[0] ?? "earliest",
    page: Number.isInteger(page) && page >= 1 && page <= 1000 ? page : 1,
  };
}

export type DoctorFilters = ReturnType<typeof parseFilters>;

export function toQuery(filters: DoctorFilters): DoctorsQuery {
  return {
    q: filters.text.trim() || undefined,
    department_id: filters.departmentId ?? undefined,
    date: filters.date ?? undefined,
    session: filters.session ?? undefined,
    title_group: filters.titles,
    gender: filters.genders,
    fee_band: filters.fees,
    accepts_bhyt: filters.bhyt || undefined,
    sort: filters.sort,
    page: filters.page,
    page_size: PAGE_SIZE,
  };
}

export const doctorsKey = (query: DoctorsQuery) => ["doctors", query] as const;
export const DEPARTMENTS_KEY = ["departments"] as const;
export const HOSPITAL_KEY = ["hospital"] as const;
