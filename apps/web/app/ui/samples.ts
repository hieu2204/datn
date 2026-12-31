import type { Appointment, Day, Department, DoctorCard, Me, Review, Role, Slot, StaffAppointment } from "@/lib/api/types";

/* Dữ liệu mẫu chỉ để trưng bày component ở /ui. Trang thật không được dùng tệp này. */

const cardiology = { id: "tim-mach", name: "Tim mạch", location: "Tầng 3, nhà B" };
const at = (date: string, time: string) => `${date}T${time}:00+07:00`;
const refs = (doctorId: string, date: string, times: string[]) => times.map((time) => ({ doctor_id: doctorId, starts_at: at(date, time), time }));

export const doctors: DoctorCard[] = [
  {
    id: "le-minh",
    name: "Lê Minh",
    display_name: "ThS.BS Lê Minh",
    title: "ThS.BS",
    photo_url: "/images/doctors/le-minh.webp",
    room: "Tầng 3, nhà B",
    fee: 300_000,
    department: cardiology,
    gender: "male",
    years_experience: 12,
    position: "Phó trưởng khoa Tim mạch",
    focus: ["Tăng huyết áp", "Bệnh mạch vành", "Siêu âm tim"],
    accepts_bhyt: true,
    rating: 4.9,
    review_count: 128,
    next_slots: refs("le-minh", "2026-12-15", ["08:30", "09:00", "09:30", "10:30"]),
    next_slots_date: "2026-12-15",
  },
  {
    id: "le-quan",
    name: "Lê Quân",
    display_name: "TS.BS Lê Quân",
    title: "TS.BS",
    photo_url: null,
    room: "Tầng 1, nhà A",
    fee: 350_000,
    department: { id: "noi-tong-quat", name: "Nội tổng quát", location: "Tầng 1, nhà A" },
    gender: "male",
    years_experience: 18,
    position: "Trưởng khoa",
    focus: ["Khám tổng quát", "Rối loạn chuyển hóa"],
    accepts_bhyt: false,
    rating: 0,
    review_count: 0,
    next_slots: [],
    next_slots_date: null,
  },
];

const departmentRows: [string, string, string, string][] = [
  ["noi-tong-quat", "Nội tổng quát", "Nội tổng quát", "Tầng 1, nhà A"],
  ["tim-mach", "Tim mạch", "Tim mạch", "Tầng 3, nhà B"],
  ["tieu-hoa", "Tiêu hóa", "Tiêu hóa", "Tầng 2, nhà A"],
  ["ho-hap", "Hô hấp", "Hô hấp", "Tầng 2, nhà B"],
  ["than-kinh", "Thần kinh", "Thần kinh", "Tầng 4, nhà B"],
  ["noi-tiet", "Nội tiết – Đái tháo đường", "Nội tiết", "Tầng 3, nhà A"],
  ["than-tiet-nieu", "Thận – Tiết niệu", "Thận – Tiết niệu", "Tầng 3, nhà A"],
  ["co-xuong-khop", "Cơ xương khớp", "Cơ xương khớp", "Tầng 1, nhà B"],
  ["tai-mui-hong", "Tai Mũi Họng", "Tai Mũi Họng", "Tầng 2, nhà C"],
  ["mat", "Mắt", "Mắt", "Tầng 2, nhà C"],
  ["rang-ham-mat", "Răng Hàm Mặt", "Răng Hàm Mặt", "Tầng 1, nhà C"],
  ["da-lieu", "Da liễu", "Da liễu", "Tầng 1, nhà C"],
  ["nhi", "Nhi", "Nhi", "Tầng 1, nhà D"],
  ["san-phu-khoa", "Sản phụ khoa", "Sản phụ khoa", "Tầng 2, nhà D"],
  ["yhct-phcn", "Y học cổ truyền – Phục hồi chức năng", "Y học cổ truyền", "Tầng 4, nhà A"],
];

export const departments: Department[] = departmentRows.map(([id, name, shortName, location]) => ({
  id,
  name,
  short_name: shortName,
  group: "Nội",
  location,
  description: `Khám và điều trị các bệnh thuộc chuyên khoa ${name}.`,
  symptoms: [],
  doctor_count: 3,
}));

const TAKEN = new Set(["08:15", "09:15", "10:15", "14:00"]);

function slot(time: string): Slot {
  return {
    time,
    starts_at: at("2026-12-15", time),
    session: time < "12:00" ? "morning" : "afternoon",
    status: TAKEN.has(time) ? "booked" : "available",
    held_by_me: false,
  };
}

export const slots: Slot[] = [
  ..."08:00 08:15 08:30 08:45 09:00 09:15 09:30 09:45 10:00 10:15 10:30 10:45".split(" "),
  ..."13:30 13:45 14:00 14:15 14:30 15:00".split(" "),
].map(slot);

export const days: Day[] = [
  { date: "2026-12-14", weekday: 1, status: "open", note: null },
  { date: "2026-12-15", weekday: 2, status: "open", note: null },
  { date: "2026-12-16", weekday: 3, status: "full", note: null },
  { date: "2026-12-17", weekday: 4, status: "leave", note: "Bác sĩ nghỉ" },
  { date: "2026-12-18", weekday: 5, status: "open", note: null },
  { date: "2026-12-19", weekday: 6, status: "no_shift", note: null },
  { date: "2026-12-20", weekday: 7, status: "no_shift", note: "Chủ nhật nghỉ" },
].map((day) => ({ ...day, status: day.status as Day["status"], available_count: day.status === "open" ? 9 : 0, slots: [] }));

const doctor = doctors[0] as DoctorCard;

export const appointment: Appointment = {
  code: "BK-20261215-0042",
  status: "confirmed",
  needs_action_reason: null,
  channel: "ai_chat",
  starts_at: at("2026-12-15", "09:00"),
  ends_at: at("2026-12-15", "09:15"),
  doctor,
  patient: {
    id: "p-an",
    full_name: "Nguyễn Văn An",
    relation: "self",
    dob: "1992-03-12",
    age: 34,
    gender: "male",
    phone_masked: "09xx xxx 678",
    bhyt_masked: "DN40xxxxxxxxx21",
    upcoming_count: 1,
  },
  reason: "Đau ngực khi leo cầu thang",
  use_bhyt: true,
  fee: 300_000,
  reschedule_count: 0,
  max_reschedules: 2,
  remind_email: true,
  notify_earlier: false,
  created_at: at("2026-12-12", "09:13"),
  checked_in_at: null,
  completed_at: null,
  cancelled_at: null,
  cancel_reason: null,
  qr_token: "mau-trung-bay-khong-dung-check-in",
  can_cancel: true,
  can_reschedule: true,
  blocked_reason: null,
  can_review: false,
  review: null,
  timeline: [
    { key: "created", state: "done", at: at("2026-12-12", "09:14") },
    { key: "email_sent", state: "done", at: at("2026-12-12", "09:14") },
    { key: "remind_24h", state: "current", at: at("2026-12-14", "09:00") },
    { key: "remind_2h", state: "upcoming", at: at("2026-12-15", "07:00") },
    { key: "check_in", state: "upcoming", at: null },
    { key: "completed", state: "upcoming", at: null },
  ],
};

export const review: Review = {
  id: "r-1",
  rating: 4,
  criteria: { chuyen_mon: 5, thai_do: 5, giai_thich: 4, thoi_gian_cho: 4 },
  comment: "Khám tốt, giá hợp lý. Bãi gửi xe hơi chật.",
  author_label: "Anh N., 47 tuổi",
  visit_date: "2026-09-22",
  status: "approved",
};

const staffRows: [string, string, string, StaffAppointment["status"], StaffAppointment["channel"]][] = [
  ["08:00", "BK-20261210-0120", "Tạ Quốc Việt", "cancelled", "ai_chat"],
  ["08:15", "BK-20261212-0064", "Cao Thị Lụa", "no_show", "web"],
  ["09:00", "BK-20261215-0042", "Nguyễn Văn An", "in_progress", "ai_chat"],
  ["09:30", "BK-20261214-0108", "Lê Thị Mai", "checked_in", "web"],
  ["09:45", "BK-20261215-0007", "Đặng Minh Châu", "confirmed", "counter"],
];

export const staffAppointments: StaffAppointment[] = staffRows.map(([time, code, name, status, channel]) => ({
  code,
  status,
  channel,
  starts_at: at("2026-12-15", time),
  ends_at: at("2026-12-15", time),
  doctor,
  patient: { id: code, full_name: name, gender: "other", age: 40, phone_masked: "09xx xxx 726", bhyt_masked: null },
  reason: null,
  doctor_note: null,
  needs_action_reason: null,
  use_bhyt: false,
  checked_in_at: null,
  started_at: null,
  completed_at: null,
  allowed_actions: status === "confirmed" ? ["check_in"] : [],
  services: [],
  payment_status: null,
  can_edit_services: false,
  no_show_excused: false,
}));

export function sampleMe(role: Role): Me {
  const names: Record<Role, string> = { patient: "Nguyễn Văn An", receptionist: "Thu Trà", doctor: "Lê Minh", admin: "Quản trị viên" };
  const homes: Record<Role, string> = { patient: "/tai-khoan", receptionist: "/le-tan", doctor: "/bs", admin: "/quan-tri" };
  return {
    id: `mau-${role}`,
    email: `${role}@antam.example`,
    full_name: names[role],
    phone_masked: null,
    role,
    doctor_id: role === "doctor" ? "le-minh" : null,
    booking_locked_until: null,
    ai_consent: false,
    google_linked: false,
    must_change_password: false,
    unread_notifications: role === "patient" ? 4 : 0,
    home_path: homes[role],
  };
}
