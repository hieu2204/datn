"use client";

import { CalendarX, Mail, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { BookingSummary } from "@/components/domain/appointment";
import { DayPicker } from "@/components/domain/day-picker";
import { HoldCountdown } from "@/components/domain/hold-countdown";
import { RatingInput } from "@/components/domain/rating";
import { SlotGrid, SlotLegend } from "@/components/domain/slot-grid";
import { StatusBadge } from "@/components/domain/status-badge";
import { Accordion } from "@/components/ui/accordion";
import { Button } from "@/components/ui/button";
import { DatePicker } from "@/components/ui/calendar";
import { Card } from "@/components/ui/card";
import { ChipGroup, FilterChip } from "@/components/ui/chip";
import { Checkbox, RadioGroup, Switch } from "@/components/ui/choice";
import { DateInput } from "@/components/ui/date-input";
import { ConfirmDialog, Dialog, Drawer } from "@/components/ui/dialog";
import { DropdownMenu } from "@/components/ui/dropdown-menu";
import { Field } from "@/components/ui/field";
import { Input, PasswordInput, Textarea } from "@/components/ui/input";
import { OtpInput } from "@/components/ui/otp-input";
import { Select } from "@/components/ui/select";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { DataTable, type Column } from "@/components/ui/table";
import { Tabs } from "@/components/ui/tabs";
import { toast, toastError } from "@/components/ui/toast";
import { Tooltip } from "@/components/ui/tooltip";
import { ApiError } from "@/lib/api/error";
import type { StaffAppointment } from "@/lib/api/types";
import { getServerNow, syncServerClock } from "@/lib/clock";
import { formatTime } from "@/lib/format";
import { channelLabels } from "@/lib/labels";
import { days, doctors, slots, staffAppointments } from "./samples";
import { Row } from "./section";

export function FormDemo() {
  const [department, setDepartment] = useState<string | null>("tim-mach");
  const [date, setDate] = useState<string | null>("2026-12-15");
  const [birthday, setBirthday] = useState("1992-03-12");
  const [otp, setOtp] = useState("482");
  const [session, setSession] = useState("morning");
  const [patient, setPatient] = useState("an");
  const [rating, setRating] = useState(4);
  return (
    <div className="grid gap-x-8 gap-y-5 md:grid-cols-2">
      <Field label="Email" required>
        <Input type="email" icon={<Mail />} defaultValue="an.nguyen@example.com" />
      </Field>
      <Field label="Mật khẩu" hint="Ít nhất 8 ký tự, có chữ và số.">
        <PasswordInput defaultValue="matkhau123" />
      </Field>
      <Field label="Số điện thoại" error="Số điện thoại phải có 10 chữ số, bắt đầu bằng 0">
        <Input inputMode="tel" defaultValue="0912" />
      </Field>
      <Field label="Chuyên khoa">
        <Select
          value={department}
          onValueChange={setDepartment}
          options={[
            { value: "tim-mach", label: "Tim mạch" },
            { value: "nhi", label: "Nhi" },
            { value: "mat", label: "Mắt", disabled: true },
          ]}
        />
      </Field>
      <Field label="Ngày khám">
        <DatePicker value={date} onChange={setDate} today="2026-12-14" min="2026-12-14" max="2027-01-13" disabledReason={(day) => (day === "2026-12-17" ? "Bác sĩ nghỉ" : null)} />
      </Field>
      <Field label="Ngày sinh">
        <DateInput value={birthday} onChange={setBirthday} />
      </Field>
      <Field label="Lý do khám" className="md:col-span-2">
        <Textarea placeholder="Ví dụ: đau ngực khi leo cầu thang" maxLength={500} />
      </Field>
      <Field label="Mã xác thực">
        <OtpInput value={otp} onChange={setOtp} />
      </Field>
      <div>
        <p className="mb-2 text-sm font-medium text-ink-muted">Buổi</p>
        <ChipGroup
          aria-label="Buổi khám"
          value={session}
          onValueChange={setSession}
          options={[
            { value: "all", label: "Cả ngày" },
            { value: "morning", label: "Sáng" },
            { value: "afternoon", label: "Chiều" },
          ]}
        />
        <div className="mt-3 flex flex-wrap gap-2">
          <FilterChip label="Tim mạch" onRemove={() => toast("Đã bỏ lọc Tim mạch")}>
            Tim mạch
          </FilterChip>
          <FilterChip label="BHYT" onRemove={() => toast("Đã bỏ lọc BHYT")}>
            BHYT
          </FilterChip>
        </div>
      </div>
      <div>
        <Checkbox label="Ghi nhớ đăng nhập" defaultChecked />
        <Checkbox label="Có nhận khám BHYT" />
        <Checkbox label="Không chọn được" disabled />
        <Switch label="Cho khách dùng trợ lý AI" description="Khách chưa đăng nhập vẫn hỏi được." defaultChecked className="mt-3" />
      </div>
      <RadioGroup
        aria-label="Người khám"
        appearance="card"
        value={patient}
        onValueChange={setPatient}
        options={[
          { value: "an", label: "Nguyễn Văn An", description: "Bản thân · 34 tuổi" },
          { value: "hoa", label: "Trần Thị Hoa", description: "Mẹ · 61 tuổi" },
        ]}
      />
      <RatingInput label="Chuyên môn" value={rating} onChange={setRating} />
    </div>
  );
}

const slotTaken = new ApiError("SLOT_TAKEN", "", 409);
const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

export function FeedbackDemo() {
  const [drawerOpen, setDrawerOpen] = useState(false);
  return (
    <>
      <Row label="Hộp thoại, ngăn kéo, thông báo nổi">
        <ConfirmDialog
          trigger={<Button variant="danger-outline">Hủy lịch</Button>}
          title="Hủy lịch hẹn này?"
          description="Giờ khám sẽ được trả lại cho người khác. Không hoàn tác được."
          confirmLabel="Hủy lịch"
          tone="danger"
          onConfirm={async () => {
            await wait(800);
            throw new ApiError("TOO_LATE", "", 409, { min_hours: 4 });
          }}
        />
        <Dialog
          trigger={<Button variant="secondary">Hộp thoại</Button>}
          title="Thêm người khám"
          description="Tối đa 5 hồ sơ cho mỗi tài khoản."
          size="md"
          footer={<Button>Lưu hồ sơ</Button>}
        >
          <Field label="Họ và tên" required>
            <Input placeholder="Nguyễn Văn An" />
          </Field>
        </Dialog>
        <Drawer open={drawerOpen} onOpenChange={setDrawerOpen} title="Bộ lọc" trigger={<Button variant="secondary">Ngăn kéo</Button>}>
          <div className="p-5">
            <Checkbox label="Nhận khám BHYT" />
          </div>
        </Drawer>
        <Button variant="secondary" onClick={() => toast.success("Đã lưu cài đặt", { description: "Áp dụng cho lần giữ chỗ kế tiếp." })}>
          Thông báo
        </Button>
        <Button variant="secondary" onClick={() => toastError(slotTaken)}>
          Lỗi API
        </Button>
        <Tooltip content="Chỉ quản trị viên thấy mục này">
          <Button variant="ghost">Chú giải</Button>
        </Tooltip>
        <DropdownMenu
          trigger={<Button variant="secondary">Menu</Button>}
          items={[
            { label: "Mở hồ sơ", href: "/ui#bac-si" },
            { label: "Xóa", icon: <Trash2 aria-hidden />, tone: "danger", separated: true, onSelect: () => toast("Đã chọn Xóa") },
          ]}
        />
      </Row>
      <Card>
        <ErrorState error={new ApiError("API_UNREACHABLE", "", 0)} onRetry={() => toast("Đang thử lại")} />
      </Card>
    </>
  );
}

export function NavigationDemo() {
  const [tab, setTab] = useState("upcoming");
  const [section, setSection] = useState("intro");
  return (
    <>
      <Tabs
        aria-label="Lịch hẹn"
        appearance="pill"
        value={tab}
        onValueChange={setTab}
        items={[
          { value: "upcoming", label: "Sắp tới", count: 2, content: "Hai lịch sắp tới." },
          { value: "completed", label: "Đã khám", count: 6, content: "Sáu lịch đã khám." },
          { value: "cancelled", label: "Đã hủy", count: 1, content: "Một lịch đã hủy." },
        ]}
      />
      <Tabs
        aria-label="Hồ sơ bác sĩ"
        value={section}
        onValueChange={setSection}
        items={[
          { value: "intro", label: "Giới thiệu", content: "Phần giới thiệu." },
          { value: "schedule", label: "Lịch làm việc", content: "Lịch làm việc trong tuần." },
        ]}
      />
      <Accordion
        defaultOpen="fee"
        items={[
          { id: "fee", title: "Đặt lịch trực tuyến có mất phí không?", content: "Bạn chỉ thanh toán phí khám tại quầy." },
          { id: "family", title: "Tôi có thể đặt lịch cho người thân không?", content: "Ở bước chọn người khám, chọn hồ sơ người thân hoặc thêm hồ sơ mới." },
        ]}
      />
    </>
  );
}

export function BookingDemo() {
  const doctor = doctors[0];
  const [date, setDate] = useState("2026-12-15");
  const [startsAt, setStartsAt] = useState("2026-12-15T09:00:00+07:00");
  const [expiresAt, setExpiresAt] = useState<string | null>(null);
  useEffect(() => {
    // Trang trưng bày không gọi API nên tự đặt giờ máy chủ khi chưa có.
    if (getServerNow() === null) syncServerClock(new Date().toISOString());
    const timer = setTimeout(() => setExpiresAt(new Date((getServerNow() ?? Date.now()) + 582_000).toISOString()));
    return () => clearTimeout(timer);
  }, []);
  return (
    <div className="grid items-start gap-6 lg:grid-cols-[1fr_25rem]">
      <Card padding="lg" className="min-w-0">
        <DayPicker days={days} value={date} onChange={setDate} onPrevious={() => undefined} canGoPrevious={false} onNext={() => undefined} calendar={{ today: "2026-12-14", max: "2027-01-13", onPick: setDate }} />
        <p className="mt-3 mb-6 text-13 text-ink-muted">Đặt trước tối đa 30 ngày. Chủ nhật bệnh viện nghỉ khám ngoại trú.</p>
        <SlotGrid slots={slots} value={startsAt} onSelect={(slot) => setStartsAt(slot.starts_at)} />
        <SlotLegend className="mt-6" />
      </Card>
      <BookingSummary doctor={doctor} startsAt={startsAt}>
        {expiresAt && <HoldCountdown expiresAt={expiresAt} />}
        <Button size="lg" fullWidth>
          Tiếp tục
        </Button>
        {expiresAt && <HoldCountdown expiresAt={expiresAt} appearance="badge" className="w-fit" />}
      </BookingSummary>
    </div>
  );
}

const columns: Column<StaffAppointment>[] = [
  { key: "time", header: "Giờ", strong: true, cell: (row) => <span className="tabular-nums">{formatTime(row.starts_at)}</span> },
  { key: "code", header: "Mã lịch", nowrap: true, cell: (row) => row.code },
  {
    key: "patient",
    header: "Bệnh nhân",
    cell: (row) => (
      <>
        <span className="block font-medium text-ink">{row.patient.full_name}</span>
        <span className="text-13">{row.patient.phone_masked}</span>
      </>
    ),
  },
  { key: "doctor", header: "Bác sĩ · Khoa", cell: (row) => `${row.doctor.display_name} · ${row.doctor.department.name}` },
  { key: "channel", header: "Kênh", cell: (row) => channelLabels[row.channel] },
  { key: "status", header: "Trạng thái", cell: (row) => <StatusBadge status={row.status} /> },
  { key: "action", header: "Thao tác", cell: (row) => (row.allowed_actions.includes("check_in") ? <Button>Check-in</Button> : "–") },
];

export function TableDemo() {
  return (
    <div className="flex flex-col gap-6">
      <DataTable
        caption="Lịch hẹn hôm nay"
        columns={columns}
        rows={staffAppointments}
        rowKey={(row) => row.code}
        renderCard={(row) => (
          <Card padding="sm">
            <div className="flex items-center justify-between gap-3">
              <span className="font-semibold">
                {formatTime(row.starts_at)} · {row.patient.full_name}
              </span>
              <StatusBadge status={row.status} />
            </div>
            <p className="mt-1 text-13 text-ink-muted">{row.code}</p>
          </Card>
        )}
      />
      <DataTable caption="Bảng rỗng" columns={columns} rows={[]} rowKey={(row) => row.code} empty={<EmptyState icon={CalendarX} title="Chưa có lịch nào" className="py-8" />} />
    </div>
  );
}
