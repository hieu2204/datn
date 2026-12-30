"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/choice";
import { Drawer } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Input, Textarea } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { toast } from "@/components/ui/toast";
import { useDepartments } from "@/features/staff/queries";
import { api } from "@/lib/api/client";
import type { Schema } from "@/lib/api/types";
import { errorMessage, fieldErrors } from "@/lib/errors";
import { formatMoney } from "@/lib/format";
import { genderLabels } from "@/lib/labels";
import { DOCTORS_KEY, splitList, type AdminDoctor } from "./shared";

type DoctorTitle = Schema<"DoctorCreate">["title"];
type Gender = Schema<"DoctorCreate">["gender"];
const titles: DoctorTitle[] = ["BS", "BS.CKI", "BS.CKII", "ThS.BS", "TS.BS", "PGS.TS.BS", "GS.TS.BS"];

export function AddDoctor({ open, onClose, onCreated }: { open: boolean; onClose: () => void; onCreated: (doctor: AdminDoctor) => void }) {
  return (
    <Drawer open={open} onOpenChange={(next) => !next && onClose()} title="Thêm bác sĩ" className="w-[min(36rem,100vw)]">
      {open && <AddDoctorForm onCreated={onCreated} />}
    </Drawer>
  );
}

function AddDoctorForm({ onCreated }: { onCreated: (doctor: AdminDoctor) => void }) {
  const client = useQueryClient();
  const departments = useDepartments();
  const [name, setName] = useState("");
  const [title, setTitle] = useState<DoctorTitle>("BS");
  const [gender, setGender] = useState<Gender>("male");
  const [departmentId, setDepartmentId] = useState("");
  const [years, setYears] = useState("");
  const [position, setPosition] = useState("Bác sĩ điều trị");
  const [focus, setFocus] = useState("");
  const [fee, setFee] = useState("");
  const [bhyt, setBhyt] = useState(true);
  const [room, setRoom] = useState("");
  const [bio, setBio] = useState("");
  const mutation = useMutation({
    mutationFn: () =>
      api.post("/admin/doctors", {
        body: {
          name: name.trim(),
          title,
          gender,
          department_id: departmentId,
          years_experience: Number(years),
          position: position.trim(),
          focus: splitList(focus),
          fee: Number(fee),
          accepts_bhyt: bhyt,
          room: room.trim(),
          bio: bio.trim(),
        },
      }),
    onSuccess: (doctor) => {
      toast.success("Đã thêm bác sĩ", { description: "Hãy xếp ca trong tuần để người bệnh đặt được lịch." });
      for (const queryKey of [DOCTORS_KEY, ["departments"], ["doctors"]]) void client.invalidateQueries({ queryKey });
      onCreated(doctor);
    },
  });
  const fields = fieldErrors(mutation.error);
  const ready = name.trim() && departmentId && years && position.trim() && fee && room.trim();
  return (
    <form
      className="flex flex-col gap-4 p-5 sm:p-6"
      onSubmit={(event) => {
        event.preventDefault();
        if (ready) mutation.mutate();
      }}
    >
      <Field label="Họ và tên" required error={fields.name} hint="Không kèm học vị.">
        <Input value={name} maxLength={200} onChange={(event) => setName(event.target.value)} />
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Học vị" required error={fields.title}>
          <Select<DoctorTitle> value={title} onValueChange={setTitle} options={titles.map((value) => ({ value, label: value }))} />
        </Field>
        <Field label="Giới tính" required error={fields.gender}>
          <Select<Gender> value={gender} onValueChange={setGender} options={(["male", "female", "other"] as const).map((value) => ({ value, label: genderLabels[value] }))} />
        </Field>
      </div>
      <Field label="Chuyên khoa" required error={fields.department_id}>
        <Select value={departmentId} onValueChange={setDepartmentId} placeholder="Chọn khoa" options={(departments.data?.items ?? []).map((item) => ({ value: item.id, label: item.name }))} />
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Số năm kinh nghiệm" required error={fields.years_experience}>
          <Input inputMode="numeric" value={years} maxLength={2} onChange={(event) => setYears(event.target.value.replace(/\D/g, ""))} />
        </Field>
        <Field label="Phí khám (đồng)" required error={fields.fee} hint={fee ? formatMoney(Number(fee)) : undefined}>
          <Input inputMode="numeric" value={fee} maxLength={8} onChange={(event) => setFee(event.target.value.replace(/\D/g, ""))} />
        </Field>
      </div>
      <Field label="Chức vụ" required error={fields.position}>
        <Input value={position} maxLength={200} onChange={(event) => setPosition(event.target.value)} />
      </Field>
      <Field label="Phòng khám" required error={fields.room}>
        <Input value={room} maxLength={200} placeholder="Tầng 2, nhà A" onChange={(event) => setRoom(event.target.value)} />
      </Field>
      <Field label="Chuyên sâu" error={fields.focus} hint="Cách nhau bằng dấu phẩy.">
        <Input value={focus} onChange={(event) => setFocus(event.target.value)} />
      </Field>
      <Field label="Giới thiệu" error={fields.bio}>
        <Textarea rows={4} maxLength={5000} value={bio} onChange={(event) => setBio(event.target.value)} />
      </Field>
      <Switch label="Nhận BHYT" checked={bhyt} onCheckedChange={setBhyt} />
      {mutation.isError && Object.keys(fields).length === 0 && <Alert tone="danger">{errorMessage(mutation.error)}</Alert>}
      <Button type="submit" loading={mutation.isPending} disabled={!ready}>
        Thêm bác sĩ
      </Button>
    </form>
  );
}
