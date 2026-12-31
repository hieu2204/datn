import type { FieldValues, Path, UseFormSetError } from "react-hook-form";
import { ApiError, type ClientErrorCode } from "@/lib/api/error";
import { dayStatusLabels } from "@/lib/labels";
import { EMERGENCY_TEXT } from "@/lib/site";
import { formatDateTime, formatDuration, formatTime } from "@/lib/format";
import type { DayStatus, ErrorCode } from "@/lib/api/types";

/* Câu chữ cho mọi mã lỗi của hợp đồng mục 6. Trang nào cũng lấy từ đây, không tự viết lại. */

type Details = Record<string, unknown>;
type Text = string | ((details: Details) => string);

const number = (value: unknown, fallback: number) => (typeof value === "number" ? value : fallback);
const waitText = (details: Details) =>
  typeof details.retry_after === "number" ? ` Hãy thử lại sau ${formatDuration(details.retry_after)}.` : " Hãy thử lại sau ít phút.";

const reviewReasons: Record<string, string> = {
  not_completed: "Chỉ đánh giá được sau khi đã khám xong.",
  expired: "Đã quá thời hạn đánh giá lịch khám này.",
  already: "Bạn đã đánh giá lịch khám này rồi.",
};

const messages = {
  VALIDATION_ERROR: "Thông tin chưa hợp lệ. Hãy kiểm tra các ô được đánh dấu.",
  OTP_INVALID: (d) =>
    typeof d.attempts_left === "number" ? `Mã không đúng. Bạn còn ${d.attempts_left} lần nhập.` : "Mã không đúng.",
  OTP_EXPIRED: "Mã đã hết hạn. Hãy bấm gửi lại mã.",
  OTP_LOCKED: (d) => `Bạn đã nhập sai quá nhiều lần.${waitText(d)}`,
  RESET_TOKEN_INVALID: "Phiên đặt lại mật khẩu đã hết hạn. Hãy yêu cầu mã mới.",
  GOOGLE_EXPIRED: "Lượt đăng nhập bằng Google đã hết hạn. Hãy thử lại.",
  UNAUTHENTICATED: "Bạn cần đăng nhập để tiếp tục.",
  SESSION_EXPIRED: "Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại.",
  INVALID_CREDENTIALS: "Email hoặc mật khẩu không đúng.",
  FORBIDDEN: "Tài khoản của bạn không có quyền dùng chức năng này.",
  PASSWORD_CHANGE_REQUIRED: "Hãy đổi mật khẩu tạm trước khi tiếp tục.",
  CSRF_FAILED: "Yêu cầu bị từ chối vì lý do bảo mật. Hãy tải lại trang rồi thử lại.",
  ACCOUNT_LOCKED: (d) =>
    typeof d.locked_until === "string"
      ? `Tài khoản tạm khóa đặt lịch tới ${formatDateTime(d.locked_until)} do vắng mặt nhiều lần. Cần hỗ trợ, gọi 1900 0000.`
      : "Tài khoản đang tạm khóa đặt lịch. Cần hỗ trợ, gọi 1900 0000.",
  NOT_FOUND: "Không tìm thấy nội dung bạn cần.",
  SLOT_TAKEN: "Giờ này vừa có người đặt. Hãy chọn giờ khác.",
  SLOT_UNAVAILABLE: (d) => {
    const label = dayStatusLabels[d.day_status as DayStatus];
    return label && d.day_status !== "open"
      ? `Không đặt được giờ này: ${label.toLocaleLowerCase("vi")}. Hãy chọn giờ khác.`
      : "Không đặt được giờ này. Hãy chọn giờ khác.";
  },
  HOLD_EXISTS: "Bạn đang giữ một giờ khám khác.",
  HOLD_EXPIRED: "Đã hết thời gian giữ chỗ. Hãy chọn lại giờ khám.",
  LIMIT_UPCOMING: (d) => `Bạn đã có ${number(d.limit, 3)} lịch sắp tới, là mức tối đa. Hãy khám hoặc hủy bớt trước khi đặt thêm.`,
  LIMIT_PROFILES: (d) => `Mỗi tài khoản có tối đa ${number(d.limit, 5)} hồ sơ người khám.`,
  PATIENT_BUSY: (d) =>
    typeof d.code === "string"
      ? `Người khám đã có lịch ${d.code} trùng giờ này. Hãy chọn giờ khác.`
      : "Người khám đã có lịch khác trùng giờ này. Hãy chọn giờ khác.",
  PATIENT_IN_USE: "Hồ sơ này còn lịch sắp tới nên chưa xóa được.",
  TOO_LATE: (d) => `Chỉ đổi hoặc hủy được trước giờ khám ít nhất ${number(d.min_hours, 4)} tiếng. Cần hỗ trợ, gọi 1900 0000.`,
  MAX_RESCHEDULES: (d) => `Lịch này đã đổi ${number(d.limit, 2)} lần, là mức tối đa.`,
  INVALID_STATE: "Lịch hẹn đã đổi trạng thái nên không làm được thao tác này. Hãy tải lại trang.",
  DOCTOR_BUSY: (d) =>
    typeof d.code === "string" ? `Bác sĩ đang khám ca ${d.code}. Hãy hoàn thành ca đó trước.` : "Bác sĩ đang khám ca khác.",
  CHECKIN_WRONG_DAY: (d) =>
    typeof d.starts_at === "string"
      ? `Lịch này hẹn lúc ${formatDateTime(d.starts_at)}, không phải hôm nay.`
      : "Lịch này không phải của hôm nay.",
  CHECKIN_TOO_LATE: (d) =>
    typeof d.starts_at === "string"
      ? `Đã quá giờ check-in của lịch hẹn lúc ${formatTime(d.starts_at)}.`
      : "Đã quá giờ check-in của lịch hẹn này.",
  REVIEW_NOT_ALLOWED: (d) => reviewReasons[String(d.reason)] ?? "Không đánh giá được lịch khám này.",
  LEAVE_CONFLICT: (d) =>
    Array.isArray(d.appointments)
      ? `Có ${d.appointments.length} lịch hẹn bị ảnh hưởng. Hãy xem danh sách trước khi lưu.`
      : "Có lịch hẹn bị ảnh hưởng. Hãy xem danh sách trước khi lưu.",
  CONVERSATION_LOCKED:
    `Cuộc trò chuyện này có dấu hiệu khẩn cấp nên không đặt lịch được. Hãy gọi ${EMERGENCY_TEXT}, hoặc mở cuộc trò chuyện mới.`,
  CHAT_GUEST_DISABLED: "Bạn cần đăng nhập để trò chuyện với trợ lý.",
  RATE_LIMITED: (d) => `Bạn thao tác hơi nhanh.${waitText(d)}`,
  PAYMENT_UNAVAILABLE: "Chưa kết nối được cổng thanh toán. Hãy thu tiền mặt hoặc thử lại.",
  INTERNAL: "Hệ thống đang gặp lỗi. Hãy thử lại sau ít phút.",
  NOT_IMPLEMENTED: "Chức năng này chưa sẵn sàng.",
  API_UNREACHABLE: "Không kết nối được máy chủ. Hãy kiểm tra mạng rồi thử lại.",
  TIMEOUT: "Máy chủ phản hồi quá lâu. Hãy thử lại.",
  STREAM_INTERRUPTED: "Kết nối bị ngắt giữa chừng. Hãy gửi lại.",
} satisfies Record<ErrorCode | ClientErrorCode, Text>;

function isKnownCode(code: string): code is ErrorCode | ClientErrorCode {
  return Object.hasOwn(messages, code);
}

/** Câu tiếng Việt cho người dùng từ bất kỳ lỗi nào. */
export function errorMessage(error: unknown): string {
  if (!(error instanceof ApiError)) return messages.INTERNAL;
  if (!isKnownCode(error.code)) return error.message || messages.INTERNAL;
  const text: Text = messages[error.code];
  return typeof text === "function" ? text(error.details) : text;
}

/** Lỗi theo trường của `VALIDATION_ERROR`: `{ email: "Email không hợp lệ" }`. */
export function fieldErrors(error: unknown): Record<string, string> {
  if (!(error instanceof ApiError) || error.code !== "VALIDATION_ERROR") return {};
  const { fields } = error.details;
  if (typeof fields !== "object" || fields === null) return {};
  return Object.fromEntries(Object.entries(fields).filter((entry): entry is [string, string] => typeof entry[1] === "string"));
}

/**
 * Gắn lỗi máy chủ vào biểu mẫu react-hook-form. Trả về câu lỗi chung để hiện trong Alert,
 * hoặc null khi mọi lỗi đã nằm ở đúng ô.
 */
export function applyFormError<T extends FieldValues>(
  error: unknown,
  setError: UseFormSetError<T>,
  knownFields: readonly Path<T>[],
): string | null {
  const entries = Object.entries(fieldErrors(error));
  const unknown = entries.filter(([name]) => !knownFields.includes(name as Path<T>));
  for (const [name, message] of entries) {
    if (knownFields.includes(name as Path<T>)) setError(name as Path<T>, { type: "server", message });
  }
  if (entries.length === 0) return errorMessage(error);
  return unknown.length > 0 ? unknown.map(([, message]) => message).join(" ") : null;
}
