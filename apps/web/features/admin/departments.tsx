"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { PencilLine, Plus } from "lucide-react";
import { useState } from "react";
import { DeptIcon } from "@/components/domain/dept-icon";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Drawer } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Input, Textarea } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/states";
import { toast } from "@/components/ui/toast";
import { useDepartments } from "@/features/staff/queries";
import { api } from "@/lib/api/client";
import type { Schema } from "@/lib/api/types";
import { errorMessage, fieldErrors } from "@/lib/errors";
import { splitList } from "./shared";

type Department = Schema<"DepartmentOut">;
const NEW_GROUP = "__new__";

export function Departments() {
  const query = useDepartments();
  const client = useQueryClient();
  const [editing, setEditing] = useState<Department | "new" | null>(null);
  const items = query.data?.items ?? [];

  if (query.isLoadingError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} retrying={query.isFetching} />;

  return (
    <>
      <div className="mb-4 flex justify-end">
        <Button onClick={() => setEditing("new")} data-testid="them-khoa">
          <Plus aria-hidden />
          Thêm khoa
        </Button>
      </div>
      {query.isPending ? (
        <LoadingRegion label="Đang tải chuyên khoa" className="grid gap-3 sm:grid-cols-2">
          <Skeleton className="h-24 rounded-16" />
          <Skeleton className="h-24 rounded-16" />
        </LoadingRegion>
      ) : (
        <ul className="grid gap-3 sm:grid-cols-2">
          {items.map((item) => (
            <li key={item.id} className="flex items-center gap-3 rounded-16 border border-line bg-surface p-4 shadow-xs">
              <DeptIcon id={item.id} />
              <div className="min-w-0 flex-1">
                <p className="font-medium">{item.name}</p>
                <p className="text-13 text-ink-muted">
                  {item.group} · {item.location} · {item.doctor_count} bác sĩ
                </p>
              </div>
              <Button variant="secondary" size="sm" aria-label={`Sửa khoa ${item.name}`} onClick={() => setEditing(item)}>
                <PencilLine aria-hidden />
                Sửa
              </Button>
            </li>
          ))}
        </ul>
      )}
      <Drawer open={editing !== null} onOpenChange={(open) => !open && setEditing(null)} title={editing === "new" ? "Thêm khoa" : "Sửa khoa"} className="w-[min(32rem,100vw)]">
        {editing && (
          <DepartmentForm
            key={editing === "new" ? "new" : editing.id}
            department={editing === "new" ? null : editing}
            groups={[...new Set(items.map((item) => item.group))]}
            onSaved={() => {
              setEditing(null);
              // Trang công khai, bộ lọc và ô chọn khoa đều đọc cùng danh sách này.
              void client.invalidateQueries({ queryKey: ["departments"] });
            }}
          />
        )}
      </Drawer>
    </>
  );
}

function DepartmentForm({ department, groups, onSaved }: { department: Department | null; groups: string[]; onSaved: () => void }) {
  const [name, setName] = useState(department?.name ?? "");
  const [shortName, setShortName] = useState(department?.short_name ?? "");
  const [group, setGroup] = useState(department?.group ?? groups[0] ?? NEW_GROUP);
  const [newGroup, setNewGroup] = useState("");
  const [location, setLocation] = useState(department?.location ?? "");
  const [description, setDescription] = useState(department?.description ?? "");
  const [symptoms, setSymptoms] = useState(department?.symptoms.join(", ") ?? "");
  const groupName = group === NEW_GROUP ? newGroup.trim() : group;
  const body = {
    name: name.trim(),
    short_name: shortName.trim() || name.trim(),
    group: groupName,
    location: location.trim(),
    description: description.trim(),
    symptoms: splitList(symptoms),
  };
  const mutation = useMutation({
    mutationFn: () => (department ? api.patch("/admin/departments/{department_id}", { params: { department_id: department.id }, body }) : api.post("/admin/departments", { body })),
    onSuccess: () => {
      toast.success(department ? "Đã lưu khoa" : "Đã thêm khoa", { description: department ? undefined : "Thêm bác sĩ cho khoa ở mục Bác sĩ." });
      onSaved();
    },
  });
  const fields = fieldErrors(mutation.error);
  const ready = body.name && body.group && body.location && body.description;
  return (
    <form
      className="flex flex-col gap-4 p-5 sm:p-6"
      onSubmit={(event) => {
        event.preventDefault();
        if (ready) mutation.mutate();
      }}
    >
      <Field label="Tên khoa" required error={fields.name}>
        <Input value={name} maxLength={200} placeholder="Nội tiết" onChange={(event) => setName(event.target.value)} />
      </Field>
      <Field label="Tên ngắn" error={fields.short_name} hint="Để trống thì dùng tên khoa.">
        <Input value={shortName} maxLength={200} onChange={(event) => setShortName(event.target.value)} />
      </Field>
      <Field label="Nhóm" required error={group === NEW_GROUP ? null : fields.group}>
        <Select value={group} onValueChange={setGroup} options={[...groups.map((item) => ({ value: item, label: item })), { value: NEW_GROUP, label: "Nhóm mới" }]} />
      </Field>
      {group === NEW_GROUP && (
        <Field label="Tên nhóm mới" required error={fields.group}>
          <Input value={newGroup} maxLength={200} onChange={(event) => setNewGroup(event.target.value)} />
        </Field>
      )}
      <Field label="Vị trí" required error={fields.location}>
        <Input value={location} maxLength={200} placeholder="Tầng 2, nhà A" onChange={(event) => setLocation(event.target.value)} />
      </Field>
      <Field label="Mô tả" required error={fields.description}>
        <Textarea rows={3} maxLength={1000} value={description} onChange={(event) => setDescription(event.target.value)} />
      </Field>
      <Field label="Triệu chứng thường gặp" error={fields.symptoms} hint="Cách nhau bằng dấu phẩy. Trợ lý AI dựa vào đây để gợi ý khoa.">
        <Textarea rows={3} value={symptoms} placeholder="khát nước nhiều, sụt cân" onChange={(event) => setSymptoms(event.target.value)} />
      </Field>
      {mutation.isError && Object.keys(fields).length === 0 && <Alert tone="danger">{errorMessage(mutation.error)}</Alert>}
      <Button type="submit" loading={mutation.isPending} disabled={!ready}>
        {department ? "Lưu khoa" : "Thêm khoa"}
      </Button>
    </form>
  );
}
