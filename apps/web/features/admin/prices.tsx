"use client";

import { PencilLine, Plus, ReceiptText, Trash2 } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { PageHeader } from "@/components/layout/page-header";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/choice";
import { ConfirmDialog, Drawer } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Input, SearchInput } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { DataTable } from "@/components/ui/table";
import { toast } from "@/components/ui/toast";
import { fold } from "@/features/public/fold";
import { api } from "@/lib/api/client";
import type { BhytCoverage, Schema } from "@/lib/api/types";
import { errorMessage, fieldErrors } from "@/lib/errors";
import { formatMoney } from "@/lib/format";
import { bhytCoverageLabels } from "@/lib/labels";
import { ADMIN_KEY } from "./shared";

type AdminService = Schema<"AdminService">;
const PRICES_KEY = [...ADMIN_KEY, "services"];
const NEW_GROUP = "nhom-moi";
const priceText = (item: AdminService) => `${item.price_from ? "Từ " : ""}${formatMoney(item.price)}`;

export function Prices() {
  const client = useQueryClient();
  const [q, setQ] = useState("");
  const [editing, setEditing] = useState<AdminService | "new" | null>(null);
  const query = useQuery({ queryKey: PRICES_KEY, queryFn: ({ signal }) => api.get("/admin/services", { signal }) });
  const items = query.data?.items ?? [];
  const words = fold(q).split(" ").filter(Boolean);
  const rows = items.filter((item) => words.every((word) => fold(`${item.code} ${item.name} ${item.group_name}`).includes(word)));
  const refresh = () => void client.invalidateQueries({ queryKey: PRICES_KEY });

  const actions = (row: AdminService) => (
    <span className="flex justify-end gap-1">
      <Button variant="secondary" size="sm" aria-label={`Sửa ${row.name}`} className="max-lg:h-11" onClick={() => setEditing(row)}>
        <PencilLine aria-hidden />
        Sửa
      </Button>
      <ConfirmDialog
        trigger={
          <Button variant="ghost" size="icon-sm" aria-label={`Xóa ${row.name}`} className="text-danger max-lg:size-11">
            <Trash2 aria-hidden />
          </Button>
        }
        title={`Xóa “${row.name}”?`}
        description="Dịch vụ sẽ mất khỏi trang bảng giá và không khôi phục được. Lịch hẹn đã đặt không bị ảnh hưởng."
        confirmLabel="Xóa dịch vụ"
        tone="danger"
        onConfirm={async () => {
          await api.del("/admin/services/{code}", { params: { code: row.code } });
          toast.success("Đã xóa dịch vụ");
          refresh();
        }}
      />
    </span>
  );

  return (
    <>
      <PageHeader title="Bảng giá dịch vụ" icon={ReceiptText} tone="teal" description="Giá hiện trên trang công khai và trong câu trả lời của trợ lý. Phí khám của từng bác sĩ sửa ở mục Bác sĩ" />
      <div className="mt-6 mb-4 flex flex-col gap-3 sm:flex-row">
        <SearchInput aria-label="Tìm dịch vụ" placeholder="Tìm theo tên, nhóm hoặc mã" value={q} maxLength={100} onChange={(event) => setQ(event.target.value)} />
        <Button className="h-11 shrink-0 lg:h-11" disabled={!query.data} onClick={() => setEditing("new")}>
          <Plus aria-hidden />
          Thêm dịch vụ
        </Button>
      </div>
      {query.isLoadingError ? (
        <ErrorState error={query.error} onRetry={() => void query.refetch()} retrying={query.isFetching} className="rounded-16 border border-line bg-surface" />
      ) : (
        <DataTable
          caption="Bảng giá dịch vụ"
          loading={query.isPending}
          rows={rows}
          rowKey={(row) => row.code}
          columns={[
            {
              key: "name",
              header: "Dịch vụ",
              strong: true,
              cell: (row) => (
                <>
                  {row.name}
                  <span className="block text-13 font-normal text-ink-muted">{row.code}</span>
                </>
              ),
            },
            { key: "group", header: "Nhóm", cell: (row) => row.group_name },
            { key: "bhyt", header: "BHYT", nowrap: true, cell: (row) => bhytCoverageLabels[row.bhyt] },
            { key: "price", header: "Giá", align: "right", nowrap: true, strong: true, cell: (row) => <span className="tabular-nums">{priceText(row)}</span> },
            { key: "actions", header: <span className="sr-only">Thao tác</span>, align: "right", cell: actions },
          ]}
          renderCard={(row) => (
            <article className="rounded-16 border border-line bg-surface p-4 text-sm shadow-xs">
              <p className="font-medium">{row.name}</p>
              <p className="mt-0.5 text-13 text-ink-muted">
                {row.group_name} · BHYT: {bhytCoverageLabels[row.bhyt]}
              </p>
              <div className="mt-3 flex items-center justify-between gap-3">
                <span className="font-semibold tabular-nums">{priceText(row)}</span>
                {actions(row)}
              </div>
            </article>
          )}
          empty={<EmptyState icon={ReceiptText} title="Không có dịch vụ phù hợp" description="Thử từ khóa khác hoặc thêm dịch vụ mới." />}
        />
      )}
      <Drawer open={editing !== null} onOpenChange={(open) => !open && setEditing(null)} title={editing === "new" ? "Thêm dịch vụ" : "Sửa dịch vụ"} className="w-[min(30rem,100vw)]">
        {editing && (
          <ServiceForm
            key={editing === "new" ? "new" : editing.code}
            service={editing === "new" ? null : editing}
            groups={[...new Set(items.map((item) => item.group_name))]}
            onSaved={() => {
              setEditing(null);
              refresh();
            }}
          />
        )}
      </Drawer>
    </>
  );
}

function ServiceForm({ service, groups, onSaved }: { service: AdminService | null; groups: string[]; onSaved: () => void }) {
  const [code, setCode] = useState("");
  const [group, setGroup] = useState(groups[0] ?? NEW_GROUP);
  const [newGroup, setNewGroup] = useState("");
  const [name, setName] = useState(service?.name ?? "");
  const [price, setPrice] = useState(service ? String(service.price) : "");
  const [priceFrom, setPriceFrom] = useState(service?.price_from ?? false);
  const [note, setNote] = useState(service?.note ?? "");
  const [bhyt, setBhyt] = useState<BhytCoverage>(service?.bhyt ?? "no");
  const groupName = group === NEW_GROUP ? newGroup.trim() : group;
  const mutation = useMutation({
    mutationFn: () => {
      const body = { name: name.trim(), price: Number(price), price_from: priceFrom, note: note.trim() || null, bhyt };
      return service ? api.patch("/admin/services/{code}", { params: { code: service.code }, body }) : api.post("/admin/services", { body: { ...body, code: code.trim(), group_name: groupName } });
    },
    onSuccess: () => {
      toast.success(service ? "Đã lưu dịch vụ" : "Đã thêm dịch vụ");
      onSaved();
    },
  });
  const fields = fieldErrors(mutation.error);
  const ready = name.trim() && price && (service || (code.trim() && groupName));
  return (
    <form
      className="flex flex-col gap-4 p-5 sm:p-6"
      onSubmit={(event) => {
        event.preventDefault();
        if (ready) mutation.mutate();
      }}
    >
      {service ? (
        <p className="rounded-md bg-muted p-3 text-sm text-ink-muted">
          {service.code} · {service.group_name}
        </p>
      ) : (
        <>
          <Field label="Mã dịch vụ" required error={fields.code} hint="Chữ in hoa không dấu, số và dấu gạch nối. Không đổi được sau khi thêm.">
            <Input value={code} maxLength={30} placeholder="XN-MAU" onChange={(event) => setCode(event.target.value.toUpperCase())} />
          </Field>
          <Field label="Nhóm" required error={group === NEW_GROUP ? null : fields.group_name}>
            <Select value={group} onValueChange={setGroup} options={[...groups.map((item) => ({ value: item, label: item })), { value: NEW_GROUP, label: "Nhóm mới" }]} />
          </Field>
          {group === NEW_GROUP && (
            <Field label="Tên nhóm mới" required error={fields.group_name}>
              <Input value={newGroup} maxLength={200} onChange={(event) => setNewGroup(event.target.value)} />
            </Field>
          )}
        </>
      )}
      <Field label="Tên dịch vụ" required error={fields.name}>
        <Input value={name} maxLength={200} onChange={(event) => setName(event.target.value)} />
      </Field>
      <Field label="Giá (đồng)" required error={fields.price} hint={price ? formatMoney(Number(price)) : undefined}>
        <Input inputMode="numeric" value={price} maxLength={9} onChange={(event) => setPrice(event.target.value.replace(/\D/g, ""))} />
      </Field>
      <Switch label="Giá thấp nhất" description="Bật thì giá hiện kèm chữ “Từ”." checked={priceFrom} onCheckedChange={setPriceFrom} />
      <Field label="BHYT chi trả" error={fields.bhyt}>
        <Select<BhytCoverage> value={bhyt} onValueChange={setBhyt} options={(["yes", "no", "depends"] as const).map((value) => ({ value, label: bhytCoverageLabels[value] }))} />
      </Field>
      <Field label="Ghi chú" error={fields.note} hint="Không bắt buộc">
        <Input value={note} maxLength={300} onChange={(event) => setNote(event.target.value)} />
      </Field>
      {mutation.isError && Object.keys(fields).length === 0 && <Alert tone="danger">{errorMessage(mutation.error)}</Alert>}
      <Button type="submit" loading={mutation.isPending} disabled={!ready}>
        {service ? "Lưu dịch vụ" : "Thêm dịch vụ"}
      </Button>
    </form>
  );
}
