"use client";

import { CalendarOff, CalendarPlus, Check, CircleCheck, Trash2 } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { DoctorAvatar } from "@/components/domain/doctor-card";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { DatePicker } from "@/components/ui/calendar";
import { ChipGroup } from "@/components/ui/chip";
import { Switch } from "@/components/ui/choice";
import { ConfirmDialog, Drawer } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Input, Textarea } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs } from "@/components/ui/tabs";
import { toast } from "@/components/ui/toast";
import { useDepartments, useToday } from "@/features/staff/queries";
import { api } from "@/lib/api/client";
import { isApiError } from "@/lib/api/error";
import type { AffectedAppointment, LeaveSession, Schema, Session } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { errorMessage, fieldErrors } from "@/lib/errors";
import { formatDateLong, formatWeekdayNumber } from "@/lib/format";
import { leaveSessionLabels, sessionLabels } from "@/lib/labels";
import { PhotoUpload } from "./photo-upload";
import { AFFECTED_SAVED, AffectedList, conflictAppointments, DOCTORS_KEY, hasShift, type AdminDoctor, type ShiftKey } from "./shared";

type Part = "info" | "shifts" | "leaves";
type DoctorTitle = NonNullable<Schema<"DoctorUpdate">["title"]>;
const titles: DoctorTitle[] = ["BS", "BS.CKI", "BS.CKII", "ThS.BS", "TS.BS", "PGS.TS.BS", "GS.TS.BS"];

export function DoctorEditor({ doctor, onClose }: { doctor: AdminDoctor | null; onClose: () => void }) {
  return (
    <Drawer open={doctor !== null} onOpenChange={(open) => !open && onClose()} title="Sửa thông tin bác sĩ" className="w-[min(36rem,100vw)]">
      {doctor && <EditorContent key={doctor.id} doctor={doctor} />}
    </Drawer>
  );
}

function EditorContent({ doctor }: { doctor: AdminDoctor }) {
  const [part, setPart] = useState<Part>("info");
  return (
    <div className="p-5 sm:p-6">
      <div className="mb-3 flex items-center gap-4 rounded-16 bg-hero p-4">
        <DoctorAvatar doctor={doctor} size="lg" className="border-3 border-surface shadow-sm" />
        <div className="flex min-w-0 flex-col gap-1">
          <p className="text-lg font-semibold">{doctor.display_name}</p>
          <p className="text-sm text-ink-muted">
            {doctor.department.name} · {doctor.room}
          </p>
          <PhotoUpload doctor={doctor} />
        </div>
      </div>
      <Tabs<Part>
        aria-label="Phần cần sửa"
        value={part}
        onValueChange={setPart}
        items={[
          { value: "info", label: "Thông tin", content: <InfoForm doctor={doctor} /> },
          { value: "shifts", label: "Ca trong tuần", content: <ShiftForm doctor={doctor} /> },
          { value: "leaves", label: "Ngày nghỉ", count: doctor.upcoming_leaves.length, content: <LeavePanel doctor={doctor} /> },
        ]}
      />
    </div>
  );
}

const useRefreshDoctors = () => {
  const client = useQueryClient();
  return () => void client.invalidateQueries({ queryKey: DOCTORS_KEY });
};

function InfoForm({ doctor }: { doctor: AdminDoctor }) {
  const refresh = useRefreshDoctors();
  const client = useQueryClient();
  const departments = useDepartments();
  // Danh sách chưa tải xong thì vẫn hiện được khoa đang chọn.
  const departmentOptions: { id: string; name: string }[] = departments.data?.items ?? [doctor.department];
  const [name, setName] = useState(doctor.name);
  const [title, setTitle] = useState(doctor.title as DoctorTitle);
  const [departmentId, setDepartmentId] = useState(doctor.department.id);
  const [position, setPosition] = useState(doctor.position);
  const [room, setRoom] = useState(doctor.room);
  // Mỗi dòng một mục; tách theo dấu phẩy sẽ xé những mục vốn có dấu phẩy.
  const [focus, setFocus] = useState(doctor.focus.join("\n"));
  const [fee, setFee] = useState(String(doctor.fee));
  const [bhyt, setBhyt] = useState(doctor.accepts_bhyt);
  const [active, setActive] = useState(doctor.active);
  const [bio, setBio] = useState(doctor.bio);
  const feeNumber = Number(fee);
  const feeError = /^\d+$/.test(fee) && feeNumber <= 100_000_000 ? null : "Nhập số tiền bằng số, không dấu chấm.";
  const missing = !name.trim() || !position.trim() || !room.trim();
  const changes = {
    ...(name.trim() !== doctor.name && { name: name.trim() }),
    ...(title !== doctor.title && { title }),
    ...(departmentId !== doctor.department.id && { department_id: departmentId }),
    ...(position.trim() !== doctor.position && { position: position.trim() }),
    ...(room.trim() !== doctor.room && { room: room.trim() }),
    ...(focus !== doctor.focus.join("\n") && { focus: focus.split("\n").map((item) => item.trim()).filter(Boolean) }),
    ...(!feeError && feeNumber !== doctor.fee && { fee: feeNumber }),
    ...(bhyt !== doctor.accepts_bhyt && { accepts_bhyt: bhyt }),
    ...(active !== doctor.active && { active }),
    ...(bio.trim() !== doctor.bio && { bio: bio.trim() }),
  };
  const mutation = useMutation({
    mutationFn: (force: boolean) => api.patch("/admin/doctors/{doctor_id}", { params: { doctor_id: doctor.id }, body: { ...changes, force } }),
    onSuccess: (_, force) => {
      toast.success("Đã lưu thông tin bác sĩ", { description: force ? AFFECTED_SAVED : undefined });
      refresh();
      // Số bác sĩ theo khoa và trang công khai cũng đổi.
      for (const queryKey of [["departments"], ["doctors"], ["doctor", doctor.id]]) void client.invalidateQueries({ queryKey });
    },
  });
  const fields = fieldErrors(mutation.error);
  const affected = conflictAppointments(mutation.error);
  return (
    <form
      className="flex flex-col gap-5"
      onSubmit={(event) => {
        event.preventDefault();
        if (!feeError && !missing) mutation.mutate(affected !== null);
      }}
    >
      <Field label="Họ và tên" required error={name.trim() ? fields.name : "Nhập họ và tên."} hint="Không kèm học vị.">
        <Input value={name} maxLength={200} onChange={(event) => setName(event.target.value)} />
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Học vị" required error={fields.title}>
          <Select<DoctorTitle> value={title} onValueChange={setTitle} options={titles.map((value) => ({ value, label: value }))} />
        </Field>
        <Field label="Chuyên khoa" required error={fields.department_id}>
          <Select
            value={departmentId}
            onValueChange={setDepartmentId}
            options={departmentOptions.map((item) => ({ value: item.id, label: item.name }))}
          />
        </Field>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Chức vụ" required error={position.trim() ? fields.position : "Nhập chức vụ."}>
          <Input value={position} maxLength={200} onChange={(event) => setPosition(event.target.value)} />
        </Field>
        <Field label="Phòng khám" required error={room.trim() ? fields.room : "Nhập phòng khám."} hint="Lịch đã đặt giữ nguyên giờ.">
          <Input value={room} maxLength={200} onChange={(event) => setRoom(event.target.value)} />
        </Field>
      </div>
      <Field label="Chuyên sâu" error={fields.focus} hint="Mỗi dòng một mục.">
        <Textarea rows={3} value={focus} onChange={(event) => setFocus(event.target.value)} />
      </Field>
      <Field label="Phí khám (đồng)" error={feeError ?? fields.fee} hint="Lịch đã đặt giữ nguyên phí cũ.">
        <Input inputMode="numeric" value={fee} onChange={(event) => setFee(event.target.value.replace(/\D/g, ""))} />
      </Field>
      <Field label="Giới thiệu" error={fields.bio} hint="Hiện trên hồ sơ công khai.">
        <Textarea rows={5} maxLength={5000} value={bio} onChange={(event) => setBio(event.target.value)} />
      </Field>
      <Switch label="Nhận BHYT" checked={bhyt} onCheckedChange={setBhyt} />
      <Switch label="Đang nhận khám" description="Tắt thì bác sĩ không hiện khi tìm và không nhận lịch mới." checked={active}
        onCheckedChange={(next) => {
          mutation.reset();
          setActive(next);
        }}
      />
      {affected && <AffectedList items={affected} />}
      {mutation.isError && !affected && Object.keys(fields).length === 0 && <Alert tone="danger">{errorMessage(mutation.error)}</Alert>}
      <Button type="submit" variant={affected ? "danger" : "primary"} loading={mutation.isPending} disabled={Object.keys(changes).length === 0 || feeError !== null || missing}>
        {affected ? "Vẫn ngừng nhận khám" : "Lưu thông tin"}
      </Button>
    </form>
  );
}

function ShiftForm({ doctor }: { doctor: AdminDoctor }) {
  const refresh = useRefreshDoctors();
  const [shifts, setShifts] = useState<ShiftKey[]>(doctor.shifts);
  const mutation = useMutation({
    mutationFn: (force: boolean) => api.put("/admin/doctors/{doctor_id}/shifts", { params: { doctor_id: doctor.id }, body: { shifts, force } }),
    onSuccess: (_, force) => {
      toast.success("Đã lưu ca làm việc", { description: force ? AFFECTED_SAVED : undefined });
      refresh();
    },
  });
  const affected = conflictAppointments(mutation.error);
  const dirty = shifts.length !== doctor.shifts.length || shifts.some((shift) => !hasShift(doctor.shifts, shift.weekday, shift.session));

  function toggle(weekday: number, session: Session) {
    mutation.reset();
    setShifts((current) => (hasShift(current, weekday, session) ? current.filter((shift) => shift.weekday !== weekday || shift.session !== session) : [...current, { weekday, session }]));
  }

  return (
    <div className="flex flex-col gap-5">
      <p className="text-sm text-ink-muted">Bấm từng ô để bật hoặc tắt ca. Buổi sáng 07:00–11:30, buổi chiều 13:00–17:00.</p>
      <div className="overflow-hidden rounded-md border border-line">
        {[1, 2, 3, 4, 5, 6, 7].map((weekday) => (
          <div key={weekday} role="group" aria-label={formatWeekdayNumber(weekday)} className="grid grid-cols-[6rem_1fr_1fr] items-center gap-2 border-t border-line px-3 py-2 first:border-t-0">
            <span className="text-sm font-medium">{formatWeekdayNumber(weekday)}</span>
            {(["morning", "afternoon"] as const).map((session) => {
              const on = hasShift(shifts, weekday, session);
              return (
                <button
                  key={session}
                  type="button"
                  aria-pressed={on}
                  onClick={() => toggle(weekday, session)}
                  className={cn(
                    "flex min-h-11 items-center justify-center gap-1.5 rounded-8 border text-sm font-medium transition-colors",
                    on ? "border-teal-600 bg-teal-50 text-teal-700" : "border-dashed border-line-strong text-ink-muted hover:border-teal-600 hover:text-teal-700",
                  )}
                >
                  {on && <Check aria-hidden className="size-4" strokeWidth={2.5} />}
                  {sessionLabels[session]}
                </button>
              );
            })}
          </div>
        ))}
      </div>
      {affected ? (
        <>
          <AffectedList items={affected} />
          <Button variant="danger" loading={mutation.isPending} onClick={() => mutation.mutate(true)}>
            Vẫn bỏ ca này
          </Button>
        </>
      ) : (
        <>
          {mutation.isError && <Alert tone="danger">{errorMessage(mutation.error)}</Alert>}
          <Button disabled={!dirty} loading={mutation.isPending} onClick={() => mutation.mutate(false)}>
            Lưu ca làm việc
          </Button>
        </>
      )}
    </div>
  );
}

function LeavePanel({ doctor }: { doctor: AdminDoctor }) {
  const refresh = useRefreshDoctors();
  return (
    <div className="flex flex-col gap-6">
      {doctor.upcoming_leaves.length > 0 ? (
        <ul className="divide-y divide-line rounded-md border border-line">
          {doctor.upcoming_leaves.map((leave) => (
            <li key={leave.id} className="flex items-center gap-3 px-4 py-3">
              <CalendarOff aria-hidden className="size-5 shrink-0 text-warning" />
              <span className="min-w-0 flex-1 text-sm">
                <span className="block font-medium">
                  {formatDateLong(leave.date)} · {leaveSessionLabels[leave.session]}
                </span>
                <span className="block truncate text-13 text-ink-muted">{leave.reason}</span>
              </span>
              <ConfirmDialog
                trigger={
                  <Button variant="ghost" size="icon-sm" aria-label={`Bỏ ngày nghỉ ${formatDateLong(leave.date)}`} className="text-danger">
                    <Trash2 aria-hidden />
                  </Button>
                }
                title="Bỏ ngày nghỉ này?"
                description={`${doctor.display_name} sẽ nhận khám lại ${formatDateLong(leave.date)}.`}
                confirmLabel="Bỏ ngày nghỉ"
                tone="danger"
                onConfirm={async () => {
                  await api.del("/admin/doctors/{doctor_id}/leaves/{leave_id}", { params: { doctor_id: doctor.id, leave_id: leave.id } });
                  toast.success("Đã bỏ ngày nghỉ");
                  refresh();
                }}
              />
            </li>
          ))}
        </ul>
      ) : (
        <p className="rounded-md border border-dashed border-line-strong px-4 py-3.5 text-sm text-ink-muted">Chưa có ngày nghỉ sắp tới.</p>
      )}
      {/* Lưu xong thì làm mới biểu mẫu theo số ngày nghỉ. */}
      <LeaveForm key={doctor.upcoming_leaves.length} doctorId={doctor.id} onSaved={refresh} />
    </div>
  );
}

/** Danh sách lịch bị ảnh hưởng luôn hiện trước, sau đó nút Lưu mới bấm được. */
function LeaveForm({ doctorId, onSaved }: { doctorId: string; onSaved: () => void }) {
  const today = useToday();
  const [date, setDate] = useState<string | null>(null);
  const [session, setSession] = useState<LeaveSession>("full");
  const [reason, setReason] = useState("");
  const preview = useQuery({
    queryKey: [...DOCTORS_KEY, doctorId, "leave-preview", date, session],
    queryFn: ({ signal }) => api.post("/admin/doctors/{doctor_id}/leaves/preview", { params: { doctor_id: doctorId }, body: { date: date ?? "", session }, signal }),
    enabled: date !== null,
    staleTime: 0,
    gcTime: 0,
  });
  const mutation = useMutation({
    mutationFn: (force: boolean) => api.post("/admin/doctors/{doctor_id}/leaves", { params: { doctor_id: doctorId }, body: { date: date ?? "", session, reason: reason.trim(), force } }),
    onSuccess: (_, force) => {
      toast.success("Đã lưu ngày nghỉ", { description: force ? AFFECTED_SAVED : undefined });
      onSaved();
    },
  });
  // Có người vừa đặt lịch giữa lúc xem trước và lúc lưu: hiện danh sách máy chủ trả về.
  const affected: AffectedAppointment[] | undefined = conflictAppointments(mutation.error) ?? preview.data?.affected;
  const fields = fieldErrors(mutation.error);
  const showError = mutation.isError && !isApiError(mutation.error, "LEAVE_CONFLICT") && Object.keys(fields).length === 0;

  return (
    <form
      className="flex flex-col gap-5 rounded-16 bg-subtle p-5"
      onSubmit={(event) => {
        event.preventDefault();
        if (affected && reason.trim()) mutation.mutate(affected.length > 0);
      }}
    >
      <h3 className="flex items-center gap-2 font-semibold">
        <CalendarPlus aria-hidden className="size-5 text-teal-700" />
        Thêm ngày nghỉ
      </h3>
      <Field label="Ngày nghỉ" required error={fields.date}>
        <DatePicker
          value={date}
          today={today ?? ""}
          min={today ?? undefined}
          disabled={!today}
          onChange={(next) => {
            mutation.reset();
            setDate(next);
          }}
        />
      </Field>
      <ChipGroup<LeaveSession>
        aria-label="Buổi nghỉ"
        value={session}
        onValueChange={(next) => {
          mutation.reset();
          setSession(next);
        }}
        options={(["full", "morning", "afternoon"] as const).map((value) => ({ value, label: leaveSessionLabels[value] }))}
      />
      <Field label="Lý do" required error={fields.reason}>
        <Input value={reason} maxLength={200} placeholder="Ví dụ: dự hội nghị chuyên ngành" onChange={(event) => setReason(event.target.value)} />
      </Field>
      <div aria-live="polite">
        {date === null ? (
          <p className="text-13 text-ink-muted">Chọn ngày để xem lịch hẹn bị ảnh hưởng trước khi lưu.</p>
        ) : preview.isPending ? (
          <Skeleton className="h-20 rounded-md" />
        ) : preview.isError ? (
          <Alert
            tone="danger"
            action={
              <Button size="sm" variant="secondary" onClick={() => void preview.refetch()}>
                Thử lại
              </Button>
            }
          >
            Chưa kiểm tra được lịch bị ảnh hưởng. {errorMessage(preview.error)}
          </Alert>
        ) : affected && affected.length > 0 ? (
          <AffectedList items={affected} />
        ) : (
          <Alert tone="success" icon={CircleCheck}>
            Không có lịch hẹn nào bị ảnh hưởng.
          </Alert>
        )}
      </div>
      {showError && <Alert tone="danger">{errorMessage(mutation.error)}</Alert>}
      <Button type="submit" variant={affected && affected.length > 0 ? "danger" : "primary"} data-testid="leave-save" loading={mutation.isPending} disabled={!affected || preview.isError || !reason.trim()}>
        {affected && affected.length > 0 ? `Vẫn lưu, ${affected.length} lịch cần đổi` : "Lưu ngày nghỉ"}
      </Button>
    </form>
  );
}
