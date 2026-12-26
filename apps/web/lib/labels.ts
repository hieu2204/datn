import type {
  ActionReason,
  AiUse,
  AppointmentStatus,
  BhytCoverage,
  Channel,
  ChatEngine,
  DayStatus,
  Gender,
  KbKind,
  KbStatus,
  MailKind,
  Relation,
  ReviewStatus,
  Role,
  Schema,
  Session,
  LeaveSession,
  SlotStatus,
  TriageLevel,
} from "@/lib/api/types";

/* Nhãn tiếng Việt của mọi enum trong hợp đồng mục 3. Record bắt buộc đủ giá trị. */

export const roleLabels: Record<Role, string> = {
  patient: "Bệnh nhân",
  receptionist: "Lễ tân",
  doctor: "Bác sĩ",
  admin: "Quản trị viên",
};

export const accountStatusLabels: Record<Schema<"AccountStatus">, string> = {
  active: "Đang hoạt động",
  pending: "Chờ xác thực",
  disabled: "Đã khóa",
};

export const appointmentStatusLabels: Record<AppointmentStatus, string> = {
  confirmed: "Đã xác nhận",
  checked_in: "Đã đến",
  in_progress: "Đang khám",
  completed: "Đã khám",
  cancelled: "Đã hủy",
  no_show: "Vắng mặt",
};

/** Vì sao lịch hẹn cần đổi giờ hoặc hủy. */
export const actionReasonLabels: Record<ActionReason, string> = {
  doctor_leave: "Bác sĩ nghỉ",
  holiday: "Nghỉ lễ",
  shift_removed: "Bác sĩ đổi ca",
  doctor_inactive: "Bác sĩ ngừng nhận khám",
};

export const channelLabels: Record<Channel, string> = { web: "Web", ai_chat: "Trợ lý AI", counter: "Quầy" };

export const relationLabels: Record<Relation, string> = {
  self: "Bản thân",
  father: "Bố",
  mother: "Mẹ",
  child: "Con",
  spouse: "Vợ/chồng",
  other: "Khác",
};

export const genderLabels: Record<Gender, string> = { male: "Nam", female: "Nữ", other: "Khác" };

export const sessionLabels: Record<Session, string> = { morning: "Sáng", afternoon: "Chiều" };

export const leaveSessionLabels: Record<LeaveSession, string> = {
  morning: "Buổi sáng",
  afternoon: "Buổi chiều",
  full: "Cả ngày",
};

export const dayStatusLabels: Record<DayStatus, string> = {
  open: "Còn lịch",
  no_shift: "Không có ca",
  leave: "Bác sĩ nghỉ",
  holiday: "Nghỉ lễ",
  full: "Kín lịch",
  past: "Đã qua",
  out_of_range: "Quá hạn đặt trước",
};

/** Bản ngắn cho ô ngày hẹp. */
export const dayStatusShortLabels: Record<DayStatus, string> = {
  open: "Còn lịch",
  no_shift: "Không khám",
  leave: "Nghỉ",
  holiday: "Nghỉ lễ",
  full: "Kín lịch",
  past: "Hết giờ",
  out_of_range: "Chưa mở",
};

export const slotStatusLabels: Record<SlotStatus, string> = {
  available: "Còn trống",
  held: "Đang được giữ",
  booked: "Đã có người đặt",
  past: "Đã qua",
};

export const reviewStatusLabels: Record<ReviewStatus, string> = {
  pending: "Chờ kiểm duyệt",
  approved: "Đã duyệt",
  hidden: "Đã ẩn",
};

export const kbKindLabels: Record<KbKind, string> = {
  policy: "Chính sách",
  regulation: "Quy định",
  process: "Quy trình",
  guide: "Hướng dẫn",
  article: "Cẩm nang",
};

export const kbStatusLabels: Record<KbStatus, string> = {
  approved: "Đã duyệt",
  needs_check: "Cần đối chiếu",
  unreviewed: "Chưa được bác sĩ rà soát",
};

export const aiUseLabels: Record<AiUse, string> = {
  cite: "Trích dẫn được",
  cite_with_notice: "Trích kèm nhãn cần đối chiếu",
  link_only: "Chỉ dẫn liên kết",
  none: "Không dùng",
};

export const triageLevelLabels: Record<TriageLevel, string> = {
  normal: "Bình thường",
  yellow: "Cần hỏi thêm",
  red: "Khẩn cấp",
};

export const chatEngineLabels: Record<ChatEngine, string> = { basic: "Chế độ cơ bản", claude: "Claude" };

export const bhytCoverageLabels: Record<BhytCoverage, string> = {
  yes: "Có",
  no: "Không",
  depends: "Tùy trường hợp",
};

export const mailKindLabels: Record<MailKind, string> = {
  otp: "Mã xác thực",
  account_exists: "Tài khoản đã tồn tại",
  booking_confirmed: "Xác nhận lịch hẹn",
  booking_rescheduled: "Đổi lịch hẹn",
  booking_cancelled: "Hủy lịch hẹn",
  remind_24h: "Nhắc trước 24 giờ",
  remind_2h: "Nhắc trước 2 giờ",
  booking_affected: "Lịch cần đổi giờ",
};
