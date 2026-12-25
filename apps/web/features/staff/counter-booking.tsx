"use client";

import { Calendar, CalendarCheck2, CalendarPlus, Check, CircleCheck, Clock, MapPin, SearchX, Shield, Stethoscope, UserPlus, UserRound, Wallet } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { DoctorAvatar } from "@/components/domain/doctor-card";
import { SlotChips, SlotGrid, SlotLegend } from "@/components/domain/slot-grid";
import { PageHeader } from "@/components/layout/page-header";
import { Alert } from "@/components/ui/alert";
import { Avatar } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DatePicker } from "@/components/ui/calendar";
import { Card } from "@/components/ui/card";
import { Checkbox, RadioGroup } from "@/components/ui/choice";
import { DateInput } from "@/components/ui/date-input";
import { Field } from "@/components/ui/field";
import { InfoList } from "@/components/ui/info-list";
import { Input, SearchInput, Textarea } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { Tabs } from "@/components/ui/tabs";
import { api } from "@/lib/api/client";
import { isApiError } from "@/lib/api/error";
import type { Gender, Schema, SlotRef, StaffAppointment, StaffPatient } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { errorMessage, fieldErrors } from "@/lib/errors";
import { formatDateLong, formatMoney, formatTime, formatTimeRange, toDateStr } from "@/lib/format";
import { genderLabels } from "@/lib/labels";
import { QuickActions } from "./actions";
import { personFacts } from "./cells";
import { isWorking, useBookingWindow } from "./doctors-schedule";
import { PatientOption } from "./patient-lookup";
import { STAFF_KEY, useDepartments, useDoctorsSchedule, usePatientDetail, usePatientSearch } from "./queries";

type Mode = "existing" | "new";
type NewPatient = { full_name: string; dob: string; gender: Gender | null; phone: string; bhyt_number: string };
type NewPatientErrors = Partial<Record<keyof NewPatient, string>>;

const emptyPatient: NewPatient = { full_name: "", dob: "", gender: null, phone: "", bhyt_number: "" };

function checkPatient(form: NewPatient, today: string | null): NewPatientErrors {
  const errors: NewPatientErrors = {};
  if (form.full_name.trim().length < 2) errors.full_name = "Nhập họ tên đầy đủ.";
  if (!form.dob) errors.dob = "Nhập ngày sinh dạng dd/mm/yyyy.";
  else if (today && form.dob > today) errors.dob = "Ngày sinh không thể ở tương lai.";
  if (!form.gender) errors.gender = "Chọn giới tính.";
  if (!/^0\d{9}$/.test(form.phone.replace(/\s/g, ""))) errors.phone = "Số điện thoại gồm 10 số, bắt đầu bằng 0.";
  return errors;
}

interface CounterBookingProps {
  patientId: string | null;
  doctorId: string | null;
  /** ISO, từ trang Lịch bác sĩ. */
  startsAt: string | null;
}

export function CounterBooking(initial: CounterBookingProps) {
  const [round, setRound] = useState(0);
  const [booked, setBooked] = useState<StaffAppointment | null>(null);
  return (
    <>
      <PageHeader title="Đặt lịch hộ" icon={CalendarPlus} tone="teal" description="Dành cho bệnh nhân tới quầy hoặc gọi điện. Lịch được xác nhận ngay, không qua bước giữ chỗ." />
      {booked ? (
        <Booked
          appointment={booked}
          onUpdated={setBooked}
          onAgain={() => {
            setBooked(null);
            setRound((value) => value + 1);
          }}
        />
      ) : (
        <BookingForm key={round} {...(round === 0 ? initial : { patientId: null, doctorId: null, startsAt: null })} onBooked={setBooked} />
      )}
    </>
  );
}

function BookingForm({ patientId, doctorId: initialDoctor, startsAt: initialStart, onBooked }: CounterBookingProps & { onBooked: (appointment: StaffAppointment) => void }) {
  const client = useQueryClient();
  const bookingWindow = useBookingWindow();
  const { today } = bookingWindow;

  const [mode, setMode] = useState<Mode>("existing");
  const [picked, setPicked] = useState<StaffPatient | null>(null);
  const [droppedInitial, setDroppedInitial] = useState(false);
  const linked = usePatientDetail(droppedInitial ? null : patientId);
  const patient = picked ?? linked.data ?? null;
  const [form, setForm] = useState(emptyPatient);
  const [formErrors, setFormErrors] = useState<NewPatientErrors>({});

  const [department, setDepartment] = useState("all");
  const [pickedDate, setPickedDate] = useState(initialStart ? toDateStr(initialStart) : null);
  const [doctorId, setDoctorId] = useState(initialDoctor);
  const [startsAt, setStartsAt] = useState(initialStart);
  const date = pickedDate ?? today;
  const schedule = useDoctorsSchedule(date, department === "all" ? null : department);
  const items = schedule.data?.items ?? [];
  const chosen = items.find((item) => item.doctor.id === doctorId) ?? null;
  const slot = chosen?.day.slots.find((item) => item.starts_at === startsAt || Date.parse(item.starts_at) === Date.parse(startsAt ?? "")) ?? null;
  const slotLost = slot !== null && slot.status !== "available";

  const [reason, setReason] = useState("");
  const [pickedBhyt, setPickedBhyt] = useState(false);
  const detail = useQuery({
    queryKey: ["doctors", "detail", doctorId],
    queryFn: ({ signal }) => api.get("/doctors/{doctor_id}", { params: { doctor_id: doctorId ?? "" }, signal }),
    enabled: doctorId !== null,
  });
  const acceptsBhyt = detail.data?.accepts_bhyt ?? true;
  const useBhyt = acceptsBhyt && pickedBhyt;

  const mutation = useMutation({
    mutationFn: (body: Schema<"CounterBookingIn">) => api.post("/staff/appointments", { body }),
    onSuccess: onBooked,
    onError: (error) => {
      const fields = Object.entries(fieldErrors(error)).filter(([name]) => name.startsWith("new_patient."));
      if (fields.length > 0) setFormErrors(Object.fromEntries(fields.map(([name, message]) => [name.slice("new_patient.".length), message])));
    },
    onSettled: () => void client.invalidateQueries({ queryKey: STAFF_KEY }),
  });

  const ready = (mode === "new" || patient !== null) && slot !== null && !slotLost;

  function submit() {
    if (!ready || !doctorId || !slot) return;
    const common = { doctor_id: doctorId, starts_at: slot.starts_at, reason: reason.trim() || null, use_bhyt: useBhyt };
    if (mode === "existing") {
      if (patient) mutation.mutate({ ...common, patient_id: patient.id });
      return;
    }
    const errors = checkPatient(form, today);
    setFormErrors(errors);
    if (Object.keys(errors).length > 0 || !form.gender) {
      document.getElementById("chon-benh-nhan")?.scrollIntoView({ block: "start" });
      return;
    }
    const { full_name, dob, gender, phone, bhyt_number } = form;
    mutation.mutate({ ...common, new_patient: { full_name: full_name.trim(), dob, gender, phone: phone.replace(/\s/g, ""), bhyt_number: bhyt_number.trim() || null } });
  }

  function chooseSlot(next: SlotRef) {
    mutation.reset();
    setPickedDate(toDateStr(next.starts_at));
    setDoctorId(next.doctor_id);
    setStartsAt(next.starts_at);
  }

  const name = mode === "new" ? form.full_name.trim() : patient?.full_name;
  const windowFailed = date === null && bookingWindow.error;

  return (
    <div className="mt-6 grid grid-cols-1 items-start gap-5 xl:grid-cols-[minmax(0,1fr)_21.5rem]">
      <div className="flex min-w-0 flex-col gap-5">
        <Step number={1} id="chon-benh-nhan" title="Bệnh nhân" done={mode === "new" ? form.full_name.trim().length > 1 && form.dob !== "" : patient !== null}>
          <Tabs<Mode>
            aria-label="Chọn cách nhập bệnh nhân"
            appearance="pill"
            value={mode}
            onValueChange={setMode}
            items={[
              {
                value: "existing",
                label: "Đã có hồ sơ",
                icon: <UserRound aria-hidden className="max-sm:hidden" />,
                content:
                  patient !== null ? (
                    <ChosenPatient
                      patient={patient}
                      onChange={() => {
                        setPicked(null);
                        setDroppedInitial(true);
                      }}
                    />
                  ) : linked.isLoading ? (
                    <Skeleton className="h-20 rounded-md" />
                  ) : (
                    <PatientPicker onPick={setPicked} onCreate={() => setMode("new")} />
                  ),
              },
              {
                value: "new",
                label: "Bệnh nhân mới",
                icon: <UserPlus aria-hidden className="max-sm:hidden" />,
                content: (
                  <NewPatientFields
                    value={form}
                    errors={formErrors}
                    onChange={(patch) => {
                      setForm((current) => ({ ...current, ...patch }));
                      setFormErrors((current) => Object.fromEntries(Object.entries(current).filter(([key]) => !(key in patch))));
                    }}
                  />
                ),
              },
            ]}
          />
        </Step>

        <Step number={2} title="Bác sĩ và giờ khám" done={slot !== null && !slotLost}>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <DepartmentField value={department} onChange={setDepartment} />
            <Field label="Ngày khám">
              <DatePicker
                value={date}
                today={today ?? ""}
                min={today ?? undefined}
                max={bookingWindow.max}
                disabled={!today}
                onChange={(next) => {
                  mutation.reset();
                  setPickedDate(next);
                  setStartsAt(null);
                }}
              />
            </Field>
          </div>
          <div className={cn("mt-5 transition-opacity", schedule.isPlaceholderData && "pointer-events-none opacity-60")}>
            {schedule.isLoadingError || windowFailed ? (
              <ErrorState error={schedule.error ?? bookingWindow.error} onRetry={() => void (schedule.isLoadingError ? schedule.refetch() : bookingWindow.refetch())} />
            ) : schedule.isPending ? (
              <LoadingRegion className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {[0, 1, 2, 3].map((index) => (
                  <Skeleton key={index} className="h-19 rounded-md" />
                ))}
              </LoadingRegion>
            ) : (
              <DoctorChoices
                items={items.filter(isWorking)}
                value={doctorId}
                onChange={(id) => {
                  mutation.reset();
                  setDoctorId(id);
                  setStartsAt(null);
                }}
              />
            )}
          </div>
          {chosen && isWorking(chosen) && (
            <div className="mt-6 animate-fade-in border-t border-line pt-5">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <h3 className="font-semibold">Giờ khám của {chosen.doctor.display_name}</h3>
                <SlotLegend />
              </div>
              <SlotGrid
                slots={chosen.day.slots}
                value={slotLost ? null : (slot?.starts_at ?? null)}
                onSelect={(next) => {
                  mutation.reset();
                  setStartsAt(next.starts_at);
                }}
              />
            </div>
          )}
        </Step>

        <Step number={3} title="Thông tin thêm" optional>
          <Field label="Lý do khám" hint={`${reason.length}/500 ký tự. Chỉ bác sĩ của lịch xem được sau khi lưu.`}>
            <Textarea value={reason} maxLength={500} rows={3} placeholder="Ví dụ: tái khám sau 1 tháng, mang theo kết quả xét nghiệm" onChange={(event) => setReason(event.target.value)} />
          </Field>
          <Checkbox className="mt-3" label="Dùng thẻ BHYT" description={acceptsBhyt ? "Bệnh nhân mang thẻ và giấy tờ tùy thân tới quầy" : `${chosen?.doctor.display_name ?? "Bác sĩ này"} không nhận khám BHYT.`} disabled={!acceptsBhyt} checked={useBhyt} onCheckedChange={setPickedBhyt} />
        </Step>
      </div>

      <Card radius="lg" padding="none" className="overflow-hidden shadow-sm xl:sticky xl:top-8">
        <div className="bg-primary-900 px-6 py-5 text-on-dark">
          <h2 className="text-lg font-semibold">Tóm tắt lịch hẹn</h2>
          <p className="text-sm text-on-dark-muted">Đọc lại cho bệnh nhân trước khi xác nhận</p>
        </div>
        <div className="p-6">
          {chosen && (
            <div className="mb-5 flex items-center gap-3.5 border-b border-line pb-5">
              <DoctorAvatar doctor={chosen.doctor} size="md" />
              <div className="min-w-0">
                <p className="font-semibold">{chosen.doctor.display_name}</p>
                <p className="text-13 text-ink-muted">{chosen.doctor.department.name}</p>
              </div>
            </div>
          )}
          <InfoList
            items={[
              { icon: UserRound, label: "Bệnh nhân", value: name || "Chưa chọn" },
              { icon: Calendar, label: "Ngày", value: date ? formatDateLong(date) : "Chưa chọn" },
              { icon: Clock, label: "Giờ", value: slot && !slotLost ? <span className="text-base text-primary-700 tabular-nums">{slot.time}</span> : "Chưa chọn" },
              { icon: MapPin, label: "Phòng", value: chosen?.doctor.room },
              { icon: Shield, label: "BHYT", value: useBhyt ? "Có dùng" : "Không dùng" },
              { icon: Wallet, label: "Phí khám", value: chosen && formatMoney(chosen.doctor.fee) },
            ]}
          />
          {/* Lỗi máy chủ đứng trước vì có kèm giờ gợi ý; lịch tải lại xong vẫn phải còn đó. */}
          {mutation.isError ? (
            <BookingError error={mutation.error} onPick={chooseSlot} />
          ) : (
            slotLost && (
              <Alert tone="warning" className="mt-5">
                Giờ {slot.time} vừa có người đặt. Hãy chọn giờ khác.
              </Alert>
            )
          )}
          <Button size="lg" fullWidth className="mt-6" data-testid="confirm-booking" disabled={!ready} loading={mutation.isPending} onClick={submit}>
            Xác nhận đặt lịch
          </Button>
          <p className="mt-3 text-center text-13 text-ink-muted">Phí khám thanh toán tại quầy.</p>
        </div>
      </Card>
    </div>
  );
}

function BookingError({ error, onPick }: { error: unknown; onPick: (slot: SlotRef) => void }) {
  const raw = isApiError(error, "SLOT_TAKEN") ? error.details.suggestions : null;
  const suggestions = Array.isArray(raw) ? (raw as SlotRef[]) : [];
  return (
    <Alert tone="danger" className="mt-5">
      <p>{errorMessage(error)}</p>
      {suggestions.length > 0 && (
        <>
          <p className="mt-2 mb-2 font-medium">Giờ gần nhất còn trống</p>
          <SlotChips slots={suggestions} onSelect={onPick} />
        </>
      )}
    </Alert>
  );
}

function Step({ number, title, done = false, optional = false, id, children }: { number: number; title: string; done?: boolean; optional?: boolean; id?: string; children: ReactNode }) {
  return (
    <Card radius="lg" id={id} className="scroll-mt-20">
      <h2 className="mb-4 flex items-center gap-3 text-lg font-semibold">
        <span aria-hidden className={cn("flex size-8 items-center justify-center rounded-full text-sm transition-colors", done ? "bg-teal-600 text-on-primary" : "bg-teal-50 text-teal-700")}>
          {done ? <Check className="size-4" strokeWidth={3} /> : number}
        </span>
        {title}
        {optional && <span className="text-sm font-normal text-ink-muted">Không bắt buộc</span>}
      </h2>
      {children}
    </Card>
  );
}

function PatientPicker({ onPick, onCreate }: { onPick: (patient: StaffPatient) => void; onCreate: () => void }) {
  const [draft, setDraft] = useState("");
  const [q, setQ] = useState("");
  const search = usePatientSearch(q);
  return (
    <>
      <form
        role="search"
        className="flex gap-2.5"
        onSubmit={(event) => {
          event.preventDefault();
          setQ(draft.trim());
        }}
      >
        <SearchInput aria-label="Tìm bệnh nhân" placeholder="Số điện thoại hoặc họ tên" value={draft} maxLength={100} onChange={(event) => setDraft(event.target.value)} />
        <Button type="submit" variant="secondary" className="h-11 lg:h-11" disabled={!draft.trim()} loading={search.isFetching}>
          Tìm
        </Button>
      </form>
      {search.isError && <ErrorState error={search.error} onRetry={() => void search.refetch()} />}
      {search.data &&
        (search.data.items.length === 0 ? (
          <EmptyState
            icon={SearchX}
            title="Chưa có hồ sơ này"
            className="py-8"
            action={
              <Button variant="soft" onClick={onCreate}>
                <UserPlus aria-hidden />
                Tạo bệnh nhân mới
              </Button>
            }
          />
        ) : (
          <ul className="mt-3 max-h-72 divide-y divide-line overflow-y-auto rounded-md border border-line">
            {search.data.items.map((patient) => (
              <li key={patient.id}>
                <PatientOption patient={patient} selected={false} onSelect={() => onPick(patient)} />
              </li>
            ))}
          </ul>
        ))}
    </>
  );
}

function ChosenPatient({ patient, onChange }: { patient: StaffPatient; onChange: () => void }) {
  return (
    <div className="flex flex-wrap items-center gap-4 rounded-md border border-primary-200 bg-primary-50 p-4">
      <Avatar name={patient.full_name} size="md" tone="primary" className="bg-surface" />
      <div className="min-w-0 flex-1 basis-52">
        <p className="font-semibold">{patient.full_name}</p>
        <p className="text-13 text-ink-muted tabular-nums">
          {personFacts(patient)} · {patient.phone_masked ?? "Chưa có số điện thoại"}
          {patient.bhyt_masked && ` · BHYT ${patient.bhyt_masked}`}
        </p>
      </div>
      <Button variant="secondary" size="sm" className="max-lg:h-11" onClick={onChange}>
        Đổi người
      </Button>
    </div>
  );
}

function NewPatientFields({ value, errors, onChange }: { value: NewPatient; errors: NewPatientErrors; onChange: (patch: Partial<NewPatient>) => void }) {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
      <Field label="Họ và tên" required error={errors.full_name}>
        <Input value={value.full_name} maxLength={100} autoComplete="off" onChange={(event) => onChange({ full_name: event.target.value })} />
      </Field>
      <Field label="Ngày sinh" required error={errors.dob}>
        <DateInput value={value.dob} autoComplete="off" onChange={(dob) => onChange({ dob })} />
      </Field>
      <Field label="Số điện thoại" required error={errors.phone}>
        <Input inputMode="tel" value={value.phone} maxLength={20} autoComplete="off" onChange={(event) => onChange({ phone: event.target.value })} />
      </Field>
      <Field label="Số thẻ BHYT" error={errors.bhyt_number} hint="2 chữ và 13 số. Hệ thống chỉ lưu dạng che bớt.">
        <Input value={value.bhyt_number} maxLength={30} autoComplete="off" onChange={(event) => onChange({ bhyt_number: event.target.value.toUpperCase() })} />
      </Field>
      <Field label="Giới tính" required error={errors.gender} className="sm:col-span-2">
        <RadioGroup<Gender> aria-label="Giới tính" orientation="horizontal" value={value.gender} onValueChange={(gender) => onChange({ gender })} options={(["male", "female", "other"] as const).map((gender) => ({ value: gender, label: genderLabels[gender] }))} />
      </Field>
    </div>
  );
}

function DepartmentField({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const departments = useDepartments();
  return (
    <Field label="Chuyên khoa">
      <Select value={value} onValueChange={onChange} options={[{ value: "all", label: "Tất cả chuyên khoa" }, ...(departments.data?.items ?? []).map((item) => ({ value: item.id, label: item.name }))]} />
    </Field>
  );
}

function DoctorChoices({ items, value, onChange }: { items: { doctor: StaffAppointment["doctor"]; day: { available_count: number } }[]; value: string | null; onChange: (id: string) => void }) {
  if (items.length === 0) return <EmptyState icon={Stethoscope} title="Không có bác sĩ khám ngày này" description="Chọn ngày khác hoặc chuyên khoa khác." className="py-8" />;
  return (
    <ul className="grid max-h-[26rem] grid-cols-1 gap-3 overflow-y-auto p-0.5 sm:grid-cols-2">
      {items.map(({ doctor, day }) => {
        const selected = doctor.id === value;
        const full = day.available_count === 0;
        return (
          <li key={doctor.id}>
            <button
              type="button"
              aria-pressed={selected}
              disabled={full}
              onClick={() => onChange(doctor.id)}
              className={cn(
                "flex w-full items-center gap-3.5 rounded-md border p-3.5 text-left transition-[border-color,background-color,box-shadow] duration-150",
                selected ? "border-primary-600 bg-primary-50 shadow-xs" : "border-line bg-surface",
                full ? "cursor-not-allowed bg-muted" : !selected && "hover:border-primary-400 hover:shadow-sm",
              )}
            >
              <DoctorAvatar doctor={doctor} size="md" />
              <span className="min-w-0 flex-1">
                <span className="block truncate font-medium">{doctor.display_name}</span>
                <span className="block truncate text-13 text-ink-muted">{doctor.department.name}</span>
              </span>
              <Badge tone={full ? "outline" : "teal"} size="sm">
                {full ? "Kín lịch" : `${day.available_count} giờ`}
              </Badge>
            </button>
          </li>
        );
      })}
    </ul>
  );
}

function Booked({ appointment, onUpdated, onAgain }: { appointment: StaffAppointment; onUpdated: (appointment: StaffAppointment) => void; onAgain: () => void }) {
  const { doctor, patient } = appointment;
  return (
    <Card radius="2xl" padding="none" className="mx-auto mt-6 max-w-2xl animate-pop-in overflow-hidden shadow-md">
      <div className="flex flex-col items-center bg-hero px-6 py-8 text-center">
        <span aria-hidden className="flex size-16 items-center justify-center rounded-full bg-success text-on-primary shadow-md">
          <CircleCheck className="size-8" />
        </span>
        <h2 className="mt-4 text-2xl font-bold" role="status">
          Đã đặt lịch cho {patient.full_name}
        </h2>
        <p className="mt-1 text-ink-muted">Đọc mã này cho bệnh nhân để check-in</p>
        <p data-testid="appointment-code" className="mt-4 rounded-md border border-dashed border-primary-400 bg-surface px-5 py-2.5 text-xl font-bold tracking-wide text-primary-700 tabular-nums">
          {appointment.code}
        </p>
      </div>
      <div className="p-6 lg:p-8">
        <div className="mb-5 flex items-center gap-4 border-b border-line pb-5">
          <DoctorAvatar doctor={doctor} size="lg" />
          <div>
            <p className="text-lg font-semibold">{doctor.display_name}</p>
            <p className="text-sm text-ink-muted">Khoa {doctor.department.name}</p>
          </div>
        </div>
        <InfoList
          items={[
            { icon: Calendar, label: "Ngày khám", value: formatDateLong(appointment.starts_at) },
            { icon: Clock, label: "Giờ khám", value: formatTimeRange(appointment.starts_at, appointment.ends_at) },
            { icon: MapPin, label: "Phòng khám", value: `${doctor.room}` },
            { icon: Wallet, label: "Phí khám", value: `${formatMoney(doctor.fee)}, thanh toán tại quầy` },
            { icon: UserRound, label: "Bệnh nhân", value: `${patient.full_name} · ${personFacts(patient)}` },
            { icon: CalendarCheck2, label: "Đã đến", value: appointment.checked_in_at && `Check-in lúc ${formatTime(appointment.checked_in_at)}` },
          ]}
        />
        <div className="mt-7 flex flex-wrap items-center gap-2.5">
          {appointment.allowed_actions.includes("check_in") && <QuickActions appointment={appointment} size="md" onDone={onUpdated} />}
          <Button variant="secondary" onClick={onAgain}>
            Đặt lịch khác
          </Button>
          <Button variant="ghost" asChild>
            <Link href="/le-tan">Về Tiếp nhận hôm nay</Link>
          </Button>
        </div>
      </div>
    </Card>
  );
}
