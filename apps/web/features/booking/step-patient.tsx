"use client";

import { ArrowLeft, ArrowRight, Plus, UserRound } from "lucide-react";
import { useId, useState } from "react";
import type { Hold, Me, Patient } from "@/lib/api/types";
import { formatDate } from "@/lib/format";
import { genderLabels, relationLabels } from "@/lib/labels";
import { Avatar } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/choice";
import { Field } from "@/components/ui/field";
import { Textarea } from "@/components/ui/input";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/states";
import { ActionBar, StepCard } from "./layout";
import { PatientDialog, PatientForm } from "./patient-form";
import { useDoctor, usePatients } from "./queries";
import { choiceClasses, RadioDot } from "./step-doctor";
import { TriageNotice } from "./triage-notice";

export const REASON_MAX = 500;

function PatientOption({ patient, checked, onSelect, onEdit }: { patient: Patient; checked: boolean; onSelect: () => void; onEdit: () => void }) {
  const facts = [genderLabels[patient.gender], formatDate(patient.dob), patient.bhyt_masked ? `BHYT ${patient.bhyt_masked}` : "Chưa có thẻ BHYT"];
  return (
    <div className="relative">
      <label className={`${choiceClasses} pr-18 sm:pr-20`}>
        <RadioDot name="patient" checked={checked} onSelect={onSelect} testId={`patient-${patient.id}`} />
        <Avatar name={patient.full_name} size="md" tone={checked ? "primary" : "muted"} className={checked ? "bg-surface" : undefined} />
        <span className="min-w-0 flex-1">
          <span className="block font-semibold">
            {patient.full_name} <span className="font-normal text-ink-muted">({relationLabels[patient.relation].toLocaleLowerCase("vi")})</span>
          </span>
          <span className="mt-0.5 block text-13 wrap-break-word text-ink-muted">{facts.join(" · ")}</span>
        </span>
      </label>
      {/* Nút nằm ngoài <label> để bấm Sửa không đổi người đang chọn. */}
      <Button variant="ghost" size="sm" onClick={onEdit} aria-label={`Sửa hồ sơ ${patient.full_name}`} className="touch-target absolute top-1/2 right-2 -translate-y-1/2 active:-translate-y-1/2 sm:right-3">
        Sửa
      </Button>
    </div>
  );
}

interface StepPatientProps {
  me: Me | null | undefined;
  hold: Hold;
  patientId: string | null;
  reason: string;
  useBhyt: boolean;
  onPatient: (id: string) => void;
  onReason: (reason: string) => void;
  onUseBhyt: (value: boolean) => void;
  onBack: () => void;
  onNext: () => void;
}

export function StepPatient({ me, hold, patientId, reason, useBhyt, onPatient, onReason, onUseBhyt, onBack, onNext }: StepPatientProps) {
  const patients = usePatients();
  const doctor = useDoctor(hold.doctor.id);
  const [editing, setEditing] = useState<Patient | "new" | null>(null);
  const [saving, setSaving] = useState(false);
  const formId = useId();

  if (patients.isPending) {
    return (
      <LoadingRegion label="Đang tải hồ sơ người khám">
        <Skeleton className="h-[30rem] rounded-lg" />
      </LoadingRegion>
    );
  }
  if (!patients.data) return <ErrorState error={patients.error} onRetry={() => void patients.refetch()} retrying={patients.isFetching} />;

  const { items, limit } = patients.data;
  const hasSelf = items.some(({ relation }) => relation === "self");
  const left = Math.max(0, limit - items.length);
  const selected = items.find(({ id }) => id === patientId);
  // Chưa biết bác sĩ có nhận BHYT hay không thì vẫn cho chọn, máy chủ quyết khi xác nhận.
  const acceptsBhyt = doctor.data?.accepts_bhyt ?? true;
  const isNew = items.length === 0;

  return (
    <StepCard>
      <h2 id="patient-heading" className="text-lg font-semibold lg:text-xl">
        Ai sẽ đi khám?
      </h2>
      {isNew ? (
        <div className="mt-4 rounded-md border border-line bg-surface p-4 sm:p-5 lg:bg-subtle">
          <div className="mb-5 flex items-center gap-3">
            <span aria-hidden className="flex size-11 shrink-0 items-center justify-center rounded-md bg-primary-50 text-primary-600">
              <UserRound className="size-5.5" strokeWidth={1.75} />
            </span>
            <p className="text-sm text-ink-muted">Bạn chưa có hồ sơ người khám. Điền một lần, lần sau chỉ cần chọn.</p>
          </div>
          <PatientForm
            formId={formId}
            hasSelf={false}
            defaultName={me?.full_name}
            onBusyChange={setSaving}
            onSaved={(patient) => {
              onPatient(patient.id);
              onNext();
            }}
          />
        </div>
      ) : (
        <>
          <div role="radiogroup" aria-labelledby="patient-heading" className="mt-4 flex flex-col gap-3">
            {items.map((patient) => (
              <PatientOption key={patient.id} patient={patient} checked={patient.id === patientId} onSelect={() => onPatient(patient.id)} onEdit={() => setEditing(patient)} />
            ))}
          </div>
          <button
            type="button"
            disabled={left === 0}
            onClick={() => setEditing("new")}
            className="mt-3 flex min-h-13 w-full items-center gap-2 rounded-md border border-dashed border-line-strong px-4 text-left text-sm font-medium text-primary-700 transition-colors hover:border-primary-600 hover:bg-primary-50 disabled:cursor-not-allowed disabled:text-ink-muted disabled:hover:border-line-strong disabled:hover:bg-transparent"
          >
            <Plus aria-hidden className="size-4 shrink-0" />
            {left > 0 ? `Thêm người đi khám mới (còn ${left}/${limit} hồ sơ)` : `Đã đủ ${limit} hồ sơ, là mức tối đa`}
          </button>
        </>
      )}

      <h2 className="mt-7 text-lg font-semibold">Lý do khám</h2>
      <Field
        className="mt-2"
        label="Mô tả triệu chứng (không bắt buộc, giúp bác sĩ chuẩn bị trước)"
        hint={
          <span className="flex justify-between gap-3">
            <span>Chỉ bác sĩ khám cho bạn đọc được.</span>
            <span className="tabular-nums">
              {reason.length}/{REASON_MAX}
            </span>
          </span>
        }
      >
        <Textarea rows={3} maxLength={REASON_MAX} value={reason} onChange={(event) => onReason(event.target.value)} placeholder="Ví dụ: đau ngực khi leo cầu thang, khoảng 1 tuần nay" data-testid="booking-reason" />
      </Field>
      <div className="mt-3 empty:hidden">
        <TriageNotice reason={reason} />
      </div>
      <Checkbox
        className="mt-3"
        label="Khám theo bảo hiểm y tế"
        description={
          !acceptsBhyt
            ? `${hold.doctor.display_name} không nhận khám BHYT.`
            : useBhyt && selected && !selected.bhyt_masked
              ? "Hồ sơ chưa có số thẻ. Nhớ mang thẻ BHYT và căn cước khi đến khám."
              : isNew && !useBhyt
                ? "Nhập mã thẻ ở trên thì mục này tự được chọn."
                : undefined
        }
        disabled={!acceptsBhyt}
        checked={useBhyt && acceptsBhyt}
        onCheckedChange={onUseBhyt}
      />

      <ActionBar
        back={
          <Button variant="ghost" size="lg" onClick={onBack} className="max-lg:px-3">
            <ArrowLeft aria-hidden />
            <span className="max-lg:sr-only">Quay lại</span>
          </Button>
        }
      >
        <Button
          size="lg"
          loading={saving}
          disabled={!isNew && !selected}
          {...(isNew ? { type: "submit" as const, form: formId } : { onClick: onNext })}
          className="flex-1 lg:w-56 lg:flex-none"
          data-testid="to-step-4"
        >
          {isNew || saving ? "Lưu và tiếp tục" : "Kiểm tra thông tin"}
          {!saving && <ArrowRight aria-hidden />}
        </Button>
      </ActionBar>

      <PatientDialog
        key={editing === "new" ? "new" : (editing?.id ?? "none")}
        open={editing !== null}
        onOpenChange={(open) => !open && setEditing(null)}
        patient={editing === "new" || editing === null ? undefined : editing}
        hasSelf={hasSelf}
        defaultName={me?.full_name}
        onSaved={(patient) => onPatient(patient.id)}
      />
    </StepCard>
  );
}
