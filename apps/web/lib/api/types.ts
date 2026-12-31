/*
  Tên ngắn cho các kiểu sinh từ openapi.json, theo cách gọi của hợp đồng mục 7.
  KHÔNG khai lại trường ở đây. Kiểu chưa có tên ngắn: `Schema<"KbDetail">` hoặc `ApiResponse<"get", "/admin/kb/{document_id}">`.
*/
import type { components } from "./schema";

type Schemas = components["schemas"];
export type Schema<Name extends keyof Schemas> = Schemas[Name];

// Enum
export type Role = Schemas["Role"];
export type AppointmentStatus = Schemas["AppointmentStatus"];
export type Channel = Schemas["Channel"];
export type Relation = Schemas["Relation"];
export type Gender = Schemas["Gender"];
export type Session = Schemas["Session"];
export type LeaveSession = Schemas["LeaveSession"];
export type DayStatus = Schemas["DayStatus"];
export type SlotStatus = Schemas["SlotStatus"];
export type ReviewStatus = Schemas["ReviewStatus"];
export type OtpPurpose = Schemas["OtpPurpose"];
export type KbKind = Schemas["KbKind"];
export type KbStatus = Schemas["KbStatus"];
export type AiUse = Schemas["AiUse"];
export type TriageLevel = Schemas["TriageLevel"];
export type ChatEngine = Schemas["ChatEngine"];
export type BhytCoverage = Schemas["BhytCoverage"];
export type MailKind = Schemas["MailKind"];
export type ActionReason = Schemas["ActionReason"];
export type ErrorCode = Schemas["ErrorCode"];

// Danh mục
export type DeptBrief = Schemas["DeptBrief"];
export type DoctorBrief = Schemas["DoctorBrief"];
export type DoctorCard = Schemas["DoctorCard"];
export type DoctorDetail = Schemas["DoctorDetail"];
export type Department = Schemas["DepartmentOut"];
export type Service = Schemas["ServiceOut"];
export type Article = Schemas["ArticleOut"];
export type Review = Schemas["ReviewOut"];
export type Criteria = Schemas["Criteria"];
export type SlotRef = Schemas["SlotRef"];
export type Slot = Schemas["SlotOut"];
export type Day = Schemas["DayOut"];

// Tài khoản và đặt lịch
export type Me = Schemas["MeOut"];
export type GoogleState = Schemas["GoogleState"];
export type Patient = Schemas["PatientOut"];
export type Hold = Schemas["HoldOut"];
export type Appointment = Schemas["AppointmentOut"];
export type TimelineItem = Schemas["TimelineItem"];
export type Notification = Schemas["NotificationOut"];

// Nhân viên
export type StaffAppointment = Schemas["StaffAppointment"];
export type StaffPatient = Schemas["StaffPatient"];
export type AffectedAppointment = Schemas["AffectedAppointment"];

// Thu phí
export type PaymentView = Schemas["PaymentView"];
export type ServiceLine = Schemas["ServiceLine"];
export type VisitResult = Schemas["VisitResultOut"];
export type PastVisit = Schemas["PastVisit"];

// Chat
export type ChatRequest = Schemas["ChatMessageIn"];
export type ChatAction = NonNullable<ChatRequest["action"]>;
export type ChatEvent = Schemas["ChatStream"]["events"][number];
export type ChatMessage = Schemas["ChatMessage"];
export type ChatCard = ChatMessage["cards"][number];
export type SourceItem = Schemas["SourceItem"];
export type EmergencyData = Schemas["EmergencyData"];
