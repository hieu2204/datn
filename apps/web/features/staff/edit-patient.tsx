"use client";

import { useQueryClient } from "@tanstack/react-query";
import { PencilLine } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/choice";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { toast } from "@/components/ui/toast";
import { api } from "@/lib/api/client";
import type { Gender, StaffPatient } from "@/lib/api/types";
import { fieldErrors } from "@/lib/errors";
import { genderLabels } from "@/lib/labels";
import { STAFF_KEY } from "./queries";

const genderOptions = (Object.keys(genderLabels) as Gender[]).map((value) => ({ value, label: genderLabels[value] }));

/** Sửa hồ sơ nhập sai tại quầy. Số điện thoại và thẻ chỉ hiện bản che: để trống là giữ nguyên. */
export function EditPatient({ patient }: { patient: StaffPatient }) {
  const client = useQueryClient();
  const initial = { full_name: patient.full_name, dob: patient.dob, gender: patient.gender, phone: "", bhyt: "", removeBhyt: false };
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState(initial);
  const [errors, setErrors] = useState<Partial<Record<string, string>>>({});
  const update = (patch: Partial<typeof initial>) => {
    setForm({ ...form, ...patch });
    setErrors({});
  };

  async function save() {
    const phone = form.phone.trim();
    const bhyt = form.bhyt.trim();
    try {
      await api.patch("/staff/patients/{patient_id}", {
        params: { patient_id: patient.id },
        body: {
          full_name: form.full_name.trim(),
          dob: form.dob,
          gender: form.gender,
          ...(phone && { phone }),
          ...(form.removeBhyt ? { bhyt_number: null } : bhyt ? { bhyt_number: bhyt } : {}),
        },
      });
    } catch (cause) {
      setErrors(fieldErrors(cause));
      throw cause;
    }
    await client.invalidateQueries({ queryKey: STAFF_KEY });
    toast.success("Đã sửa hồ sơ");
  }

  return (
    <ConfirmDialog
      open={open}
      onOpenChange={(next) => {
        // Mở lại thì lấy dữ liệu mới nhất, không giữ chữ gõ dở.
        if (next) {
          setForm(initial);
          setErrors({});
        }
        setOpen(next);
      }}
      trigger={
        <Button variant="secondary" data-testid="edit-patient">
          <PencilLine aria-hidden />
          Sửa hồ sơ
        </Button>
      }
      title="Sửa hồ sơ người bệnh"
      description="Đối chiếu giấy tờ trước khi sửa. Việc sửa được ghi vào nhật ký."
      confirmLabel="Lưu hồ sơ"
      confirmDisabled={form.full_name.trim().length < 2 || !form.dob}
      onConfirm={save}
    >
      <div className="flex flex-col gap-3">
        <Field label="Họ tên" required error={errors.full_name}>
          <Input maxLength={100} value={form.full_name} onChange={(event) => update({ full_name: event.target.value })} />
        </Field>
        <Field label="Ngày sinh" required error={errors.dob}>
          <Input type="date" value={form.dob} onChange={(event) => update({ dob: event.target.value })} />
        </Field>
        <Field label="Giới tính" required error={errors.gender}>
          <Select options={genderOptions} value={form.gender} onValueChange={(value) => update({ gender: value as Gender })} />
        </Field>
        <Field label="Số điện thoại mới" error={errors.phone} hint={`Đang lưu: ${patient.phone_masked ?? "chưa có"}. Để trống nếu giữ nguyên.`}>
          <Input type="tel" inputMode="tel" maxLength={20} value={form.phone} onChange={(event) => update({ phone: event.target.value })} />
        </Field>
        <Field label="Số thẻ BHYT mới" error={errors.bhyt_number} hint={`Đang lưu: ${patient.bhyt_masked ?? "chưa có"}. Để trống nếu giữ nguyên.`}>
          <Input maxLength={30} disabled={form.removeBhyt} value={form.bhyt} onChange={(event) => update({ bhyt: event.target.value })} />
        </Field>
        {patient.bhyt_masked && <Checkbox label="Xóa số thẻ BHYT đang lưu" checked={form.removeBhyt} onCheckedChange={(checked) => update({ removeBhyt: checked === true, bhyt: "" })} />}
      </div>
    </ConfirmDialog>
  );
}
