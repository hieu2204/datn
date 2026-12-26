"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { api, isApiError } from "@/lib/api/client";
import type { Gender, Patient, Relation } from "@/lib/api/types";
import { getServerNow } from "@/lib/clock";
import { applyFormError } from "@/lib/errors";
import { toDateStr } from "@/lib/format";
import { genderLabels, relationLabels } from "@/lib/labels";
import { useMe } from "@/lib/session";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { RadioGroup } from "@/components/ui/choice";
import { DateInput } from "@/components/ui/date-input";
import { Dialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { PATIENTS_KEY } from "./queries";

const digits = (value: string) => value.replace(/[\s.]/g, "");

const schema = z.object({
  full_name: z.string().trim().min(2, "Hãy nhập họ tên đầy đủ").max(100, "Họ tên tối đa 100 ký tự"),
  relation: z.enum(["self", "father", "mother", "child", "spouse", "other"], "Hãy chọn quan hệ"),
  dob: z
    .string()
    .min(1, "Nhập ngày sinh dạng dd/mm/yyyy")
    .refine((value) => value === "" || value <= toDateStr(getServerNow() ?? Date.now()), "Ngày sinh không thể ở tương lai"),
  gender: z.enum(["male", "female", "other"], "Hãy chọn giới tính"),
  phone: z.string().refine((value) => value === "" || /^0\d{9}$/.test(digits(value)), "Số điện thoại gồm 10 số, bắt đầu bằng 0"),
  bhyt_number: z.string().refine((value) => value === "" || /^[A-Za-z]{2}\d{13}$/.test(digits(value)), "Mã thẻ gồm 2 chữ và 13 số, ví dụ DN4010123456721"),
});
type Values = z.input<typeof schema>;
const fields = ["full_name", "relation", "dob", "gender", "phone", "bhyt_number"] as const;

interface PatientFormProps {
  /** Có thì là sửa hồ sơ. */
  patient?: Patient;
  /** Tài khoản chưa có hồ sơ "Bản thân" thì mặc định là chính mình. */
  hasSelf: boolean;
  defaultName?: string;
  onSaved: (patient: Patient) => void;
  onCancel?: () => void;
  /** Có thì biểu mẫu không vẽ nút: trang đặt nút gửi riêng bằng thuộc tính `form`. */
  formId?: string;
  onBusyChange?: (busy: boolean) => void;
}

export function PatientForm({ patient, hasSelf, defaultName = "", onSaved, onCancel, formId, onBusyChange }: PatientFormProps) {
  const { me } = useMe();
  const formRef = useRef<HTMLFormElement>(null);
  const client = useQueryClient();
  const [formError, setFormError] = useState<string | null>(null);
  const startAsSelf = !patient && !hasSelf;
  const { register, control, handleSubmit, setError, formState } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      full_name: patient?.full_name ?? (startAsSelf ? defaultName : ""),
      relation: patient?.relation ?? (startAsSelf ? "self" : undefined),
      dob: patient?.dob ?? "",
      gender: patient?.gender,
      phone: "",
      bhyt_number: "",
    },
  });
  const { errors, isSubmitting, submitCount } = formState;
  const relation = useWatch({ control, name: "relation" });

  // Nút gửi có thể nằm xa ô bị lỗi (ghim ở đáy màn hình điện thoại): đưa lỗi đầu tiên vào tầm mắt.
  useEffect(() => {
    if (submitCount > 0) formRef.current?.querySelector('[aria-invalid="true"], [role="alert"]')?.scrollIntoView({ block: "center" });
  }, [submitCount]);

  async function submit({ phone, bhyt_number: bhyt, ...values }: Values) {
    setFormError(null);
    // API chỉ trả số đã che: khi sửa, ô để trống nghĩa là giữ nguyên nên không gửi.
    const secret = {
      ...((phone || !patient) && { phone: digits(phone) || null }),
      ...((bhyt || !patient) && { bhyt_number: digits(bhyt).toUpperCase() || null }),
    };
    const body = { ...values, ...secret };
    onBusyChange?.(true);
    try {
      const saved = patient
        ? await api.patch("/patients/{patient_id}", { params: { patient_id: patient.id }, body })
        : await api.post("/patients", { body });
      await client.invalidateQueries({ queryKey: PATIENTS_KEY });
      onSaved(saved);
    } catch (error) {
      if (isApiError(error, "LIMIT_PROFILES", "NOT_FOUND")) void client.invalidateQueries({ queryKey: PATIENTS_KEY });
      setFormError(applyFormError(error, setError, fields));
    } finally {
      onBusyChange?.(false);
    }
  }

  function phoneHint(): string {
    if (patient?.phone_masked) return `Đang lưu ${patient.phone_masked}. Để trống nếu không đổi.`;
    if (!me?.phone_masked) return "Nên nhập để bệnh viện gọi được khi cần.";
    return relation === "self" ? `Để trống thì dùng số của tài khoản: ${me.phone_masked}` : `Không bắt buộc. Để trống thì bệnh viện gọi số của tài khoản: ${me.phone_masked}`;
  }

  const relations = (Object.keys(relationLabels) as Relation[]).filter((relation) => relation !== "self" || !hasSelf || patient?.relation === "self");
  return (
    <form
      ref={formRef}
      id={formId}
      noValidate
      onSubmit={(event) => {
        event.stopPropagation();
        void handleSubmit(submit)(event);
      }}
      className="grid gap-4 sm:grid-cols-2"
    >
      {formError && (
        <Alert tone="danger" className="sm:col-span-2">
          {formError}
        </Alert>
      )}
      <Field label="Họ và tên" required error={errors.full_name?.message} className="sm:col-span-2">
        <Input autoComplete="off" placeholder="Như trên giấy tờ tùy thân" {...register("full_name")} />
      </Field>
      <Field label="Quan hệ với bạn" required error={errors.relation?.message}>
        <Controller
          control={control}
          name="relation"
          render={({ field }) => (
            <Select
              value={field.value}
              onValueChange={field.onChange}
              disabled={patient?.relation === "self"}
              placeholder="Chọn quan hệ"
              options={relations.map((value) => ({ value, label: relationLabels[value] }))}
            />
          )}
        />
      </Field>
      <Field label="Ngày sinh" required error={errors.dob?.message}>
        <Controller control={control} name="dob" render={({ field }) => <DateInput {...field} autoComplete="off" />} />
      </Field>
      <Field label="Giới tính" required error={errors.gender?.message} className="sm:col-span-2">
        <Controller
          control={control}
          name="gender"
          render={({ field }) => (
            <RadioGroup
              orientation="horizontal"
              value={field.value}
              onValueChange={field.onChange}
              options={(Object.keys(genderLabels) as Gender[]).map((value) => ({ value, label: genderLabels[value] }))}
            />
          )}
        />
      </Field>
      <Field
        label="Số điện thoại"
        error={errors.phone?.message}
        hint={phoneHint()}
      >
        <Input type="tel" inputMode="tel" autoComplete="off" placeholder="0901234567" {...register("phone")} />
      </Field>
      <Field
        label="Mã thẻ BHYT"
        error={errors.bhyt_number?.message}
        hint={patient?.bhyt_masked ? `Đang lưu ${patient.bhyt_masked}. Để trống nếu không đổi.` : "Không bắt buộc. Hệ thống chỉ lưu dạng che bớt số."}
      >
        <Input autoComplete="off" autoCapitalize="characters" placeholder="DN4010123456721" {...register("bhyt_number")} />
      </Field>
      {!formId && (
        <div className="flex flex-col-reverse gap-2.5 sm:col-span-2 sm:flex-row sm:justify-end">
          {onCancel && (
            <Button variant="secondary" disabled={isSubmitting} onClick={onCancel}>
              Quay lại
            </Button>
          )}
          <Button type="submit" loading={isSubmitting}>
            {patient ? "Lưu thay đổi" : "Lưu người khám"}
          </Button>
        </div>
      )}
    </form>
  );
}

interface PatientDialogProps extends Omit<PatientFormProps, "onCancel" | "formId" | "onBusyChange"> {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function PatientDialog({ open, onOpenChange, onSaved, ...form }: PatientDialogProps) {
  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      size="md"
      title={form.patient ? "Sửa hồ sơ người khám" : "Thêm người đi khám"}
      description={form.patient ? undefined : "Hồ sơ được lưu trong tài khoản để lần sau đặt nhanh hơn."}
    >
      <PatientForm
        {...form}
        onCancel={() => onOpenChange(false)}
        onSaved={(patient) => {
          onSaved(patient);
          onOpenChange(false);
        }}
      />
    </Dialog>
  );
}
