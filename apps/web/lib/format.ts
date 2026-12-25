/* Định dạng hiển thị. Luôn theo giờ Việt Nam, không phụ thuộc múi giờ của máy. */

const TIME_ZONE = "Asia/Ho_Chi_Minh";
const DATE_ONLY = /^\d{4}-\d{2}-\d{2}$/;
const DAY_MS = 86_400_000;

/** ISO có múi giờ, `YYYY-MM-DD`, mốc ms hoặc Date. */
export type DateInput = string | number | Date;

const WEEKDAY_LONG = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật"] as const;
const WEEKDAY_SHORT = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"] as const;

const partsFormatter = new Intl.DateTimeFormat("en-GB", {
  timeZone: TIME_ZONE,
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

function toDate(value: DateInput): Date {
  // Ngày trơn được hiểu là 0 giờ ở Việt Nam.
  if (typeof value === "string" && DATE_ONLY.test(value)) return new Date(`${value}T00:00:00+07:00`);
  return new Date(value);
}

function parts(value: DateInput) {
  const found: Record<string, string> = {};
  for (const part of partsFormatter.formatToParts(toDate(value))) found[part.type] = part.value;
  return {
    year: found.year ?? "",
    month: found.month ?? "",
    day: found.day ?? "",
    hour: found.hour ?? "",
    minute: found.minute ?? "",
  };
}

/** `YYYY-MM-DD` theo giờ Việt Nam. */
export function toDateStr(value: DateInput): string {
  const { year, month, day } = parts(value);
  return `${year}-${month}-${day}`;
}

export function addDays(date: string, days: number): string {
  return toDateStr(toDate(date).getTime() + days * DAY_MS);
}

/** Số ngày lịch từ `from` tới `to`. */
export function diffDays(from: DateInput, to: DateInput): number {
  return Math.round((toDate(toDateStr(to)).getTime() - toDate(toDateStr(from)).getTime()) / DAY_MS);
}

/** 1 = thứ Hai … 7 = Chủ nhật, giống `weekday` của API. */
export function weekdayOf(value: DateInput): number {
  const day = new Date(`${toDateStr(value)}T00:00:00Z`).getUTCDay();
  return day === 0 ? 7 : day;
}

/** "15/12/2026" */
export function formatDate(value: DateInput): string {
  const { day, month, year } = parts(value);
  return `${day}/${month}/${year}`;
}

/** "15/12" */
export function formatDayMonth(value: DateInput): string {
  const { day, month } = parts(value);
  return `${day}/${month}`;
}

/** "Thứ Ba" hoặc "T3". Nhận ngày hoặc số thứ 1..7 qua `formatWeekdayNumber`. */
export function formatWeekday(value: DateInput, style: "long" | "short" = "long"): string {
  return formatWeekdayNumber(weekdayOf(value), style);
}

export function formatWeekdayNumber(weekday: number, style: "long" | "short" = "long"): string {
  return (style === "long" ? WEEKDAY_LONG : WEEKDAY_SHORT)[weekday - 1] ?? "";
}

/** "Thứ Ba, 15/12/2026" */
export function formatDateLong(value: DateInput): string {
  return `${formatWeekday(value)}, ${formatDate(value)}`;
}

/** "09:00" */
export function formatTime(value: DateInput): string {
  const { hour, minute } = parts(value);
  return `${hour}:${minute}`;
}

/** "09:00 – 09:15" */
export function formatTimeRange(start: DateInput, end: DateInput): string {
  return `${formatTime(start)} – ${formatTime(end)}`;
}

/** "15/12/2026 09:00" */
export function formatDateTime(value: DateInput): string {
  return `${formatDate(value)} ${formatTime(value)}`;
}

/** "Hôm nay, 09:12", "Hôm qua, 09:12", "Thứ Năm, 10/12" (trong 7 ngày) hoặc "02/12/2026". */
export function formatRecent(value: DateInput, now: DateInput): string {
  const age = diffDays(value, now);
  if (age === 0) return `Hôm nay, ${formatTime(value)}`;
  if (age === 1) return `Hôm qua, ${formatTime(value)}`;
  if (age > 1 && age < 7) return `${formatWeekday(value)}, ${formatDayMonth(value)}`;
  return formatDate(value);
}

const integerFormatter = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 0 });

/** "1.240" */
export function formatNumber(value: number): string {
  return integerFormatter.format(value);
}

/** "300.000đ" */
export function formatMoney(vnd: number): string {
  return `${integerFormatter.format(vnd)}đ`;
}

/** "4,9" */
export function formatDecimal(value: number, digits = 1): string {
  return new Intl.NumberFormat("vi-VN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value);
}

/** Đếm ngược "09:42"; không bao giờ âm. */
export function formatCountdown(ms: number): string {
  const total = Math.max(0, Math.ceil(ms / 1000));
  return `${String(Math.floor(total / 60)).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
}

/** Chờ bao lâu, dùng cho thông báo lỗi: "45 giây", "3 phút", "2 giờ". */
export function formatDuration(seconds: number): string {
  if (seconds < 60) return `${Math.max(1, Math.ceil(seconds))} giây`;
  if (seconds < 3600) return `${Math.ceil(seconds / 60)} phút`;
  return `${Math.ceil(seconds / 3600)} giờ`;
}

/** Chữ cái đầu của hai từ cuối: "Trần Thị Hoa" → "TH"; tên rất ngắn thì lấy cả tên: "Nguyễn Văn An" → "AN". */
export function initials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);
  const last = words.at(-1) ?? "";
  if (last.length === 2) return last.toLocaleUpperCase("vi");
  return words
    .slice(-2)
    .map((word) => word.charAt(0).toLocaleUpperCase("vi"))
    .join("");
}
