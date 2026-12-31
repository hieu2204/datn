"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { History, Plus, X } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input, Textarea } from "@/components/ui/input";
import { ErrorState } from "@/components/ui/states";
import { toast } from "@/components/ui/toast";
import { api } from "@/lib/api/client";
import type { StaffAppointment, VisitResult } from "@/lib/api/types";
import { errorMessage } from "@/lib/errors";
import { formatDateTime } from "@/lib/format";
import { STAFF_KEY } from "./queries";

type Drug = VisitResult["prescription"][number];
const emptyDrug: Drug = { name: "", dose: "", quantity: "", instruction: "" };
const columns: [keyof Drug, string][] = [
  ["name", "Tên thuốc"],
  ["dose", "Hàm lượng"],
  ["quantity", "Số lượng"],
  ["instruction", "Cách dùng"],
];

type Draft = { diagnosis: string; advice: string; prescription: Drug[] };

/* Nháp chưa lưu, giữ tới khi tải lại trang: chuyển sang bệnh nhân khác rồi quay lại vẫn còn. */
const drafts = new Map<string, Draft>();
const warnBeforeLeaving = (event: BeforeUnloadEvent) => event.preventDefault();

function keepDraft(code: string, draft: Draft | null) {
  if (draft) drafts.set(code, draft);
  else drafts.delete(code);
  if (drafts.size) window.addEventListener("beforeunload", warnBeforeLeaving);
  else window.removeEventListener("beforeunload", warnBeforeLeaving);
}

/** Kết quả khám và đơn thuốc người bệnh sẽ xem được. */
export function ResultEditor({ appointment }: { appointment: StaffAppointment }) {
  const code = appointment.code;
  const loaded = useQuery({
    queryKey: [...STAFF_KEY, "result", code],
    queryFn: ({ signal }) => api.get("/staff/appointments/{code}/result", { params: { code }, signal }),
    // Không tự tải lại: tránh đè lên chữ đang gõ.
    refetchOnWindowFocus: false,
    staleTime: Infinity,
    gcTime: 0,
  });
  if (loaded.isLoadingError) return <ErrorState error={loaded.error} onRetry={() => void loaded.refetch()} className="mt-4" />;
  if (!loaded.data) return null;
  if (!loaded.data.can_edit && !loaded.data.result) return null;
  return <ResultForm key={code} code={code} initial={loaded.data.result} canEdit={loaded.data.can_edit} />;
}

function ResultForm({ code, initial, canEdit }: { code: string; initial: VisitResult | null; canEdit: boolean }) {
  const client = useQueryClient();
  const saved: Draft = { diagnosis: initial?.diagnosis ?? "", advice: initial?.advice ?? "", prescription: initial?.prescription ?? [] };
  const [draft, setDraft] = useState<Draft>(() => drafts.get(code) ?? saved);
  const { diagnosis, advice, prescription: drugs } = draft;
  const dirty = JSON.stringify(draft) !== JSON.stringify(saved);
  const update = (patch: Partial<Draft>) => {
    const next = { ...draft, ...patch };
    setDraft(next);
    keepDraft(code, JSON.stringify(next) === JSON.stringify(saved) ? null : next);
  };
  const setDiagnosis = (value: string) => update({ diagnosis: value });
  const setAdvice = (value: string) => update({ advice: value });
  const setDrugs = (value: Drug[]) => update({ prescription: value });
  const save = useMutation({
    mutationFn: () => api.put("/staff/appointments/{code}/result", { params: { code }, body: draft }),
    onSuccess: (data) => {
      keepDraft(code, null);
      client.setQueryData([...STAFF_KEY, "result", code], data);
      // Máy chủ cắt khoảng trắng thừa: lấy đúng bản đã lưu để không báo nhầm là còn sửa.
      setDraft({ diagnosis: data.result?.diagnosis ?? "", advice: data.result?.advice ?? "", prescription: data.result?.prescription ?? [] });
      toast.success("Đã lưu kết quả khám");
    },
  });
  const incomplete = drugs.some((drug) => !drug.name.trim() || !drug.dose.trim() || !drug.quantity.trim());
  const change = (index: number, key: keyof Drug, value: string) => setDrugs(drugs.map((drug, at) => (at === index ? { ...drug, [key]: value } : drug)));

  return (
    <details className="mt-4 rounded-md border border-line p-3" data-testid="result-editor" open={drafts.has(code) || undefined}>
      <summary className="cursor-pointer text-sm font-semibold">Kết quả khám và đơn thuốc (người bệnh xem được)</summary>
      {dirty && <p className="mt-2 text-13 font-medium text-warning">Chưa lưu: người bệnh chưa thấy phần vừa sửa.</p>}
      <fieldset disabled={!canEdit} className="mt-3 flex min-w-0 flex-col gap-3">
        <Field label="Chẩn đoán">
          <Textarea rows={2} maxLength={2000} value={diagnosis} onChange={(event) => setDiagnosis(event.target.value)} />
        </Field>
        {drugs.map((drug, index) => (
          <div key={index} className="rounded-md bg-subtle p-3">
            <div className="grid grid-cols-2 gap-2">
              {columns.map(([key, label]) => (
                <Field key={key} label={label}>
                  <Input maxLength={key === "instruction" ? 200 : key === "quantity" ? 40 : 120} value={drug[key]} onChange={(event) => change(index, key, event.target.value)} />
                </Field>
              ))}
            </div>
            <Button size="sm" variant="secondary" className="mt-2" onClick={() => setDrugs(drugs.filter((_, at) => at !== index))}>
              <X aria-hidden />
              Bỏ thuốc này
            </Button>
          </div>
        ))}
        <Button size="sm" variant="secondary" disabled={drugs.length >= 30} onClick={() => setDrugs([...drugs, emptyDrug])}>
          <Plus aria-hidden />
          Thêm thuốc
        </Button>
        <Field label="Lời dặn">
          <Textarea rows={3} maxLength={2000} value={advice} onChange={(event) => setAdvice(event.target.value)} />
        </Field>
        <Button variant="secondary" data-testid="result-save" loading={save.isPending} disabled={incomplete} onClick={() => save.mutate()}>
          Lưu kết quả
        </Button>
      </fieldset>
      {save.isError && (
        <p role="alert" className="mt-2 text-13 font-medium text-danger">
          {errorMessage(save.error)}
        </p>
      )}
    </details>
  );
}

export function PastVisits({ code }: { code: string }) {
  const [open, setOpen] = useState(false);
  // Chỉ tải khi bác sĩ mở ra, vì mỗi lần xem đều được ghi nhật ký.
  const history = useQuery({
    queryKey: [...STAFF_KEY, "history", code],
    queryFn: ({ signal }) => api.get("/staff/appointments/{code}/history", { params: { code }, signal }),
    enabled: open,
    gcTime: 0,
  });
  return (
    <div className="mt-4">
      <Button size="sm" variant="secondary" aria-expanded={open} data-testid="past-visits" onClick={() => setOpen(!open)}>
        <History aria-hidden />
        Lần khám trước
      </Button>
      {open && history.data?.items.length === 0 && <p className="mt-2 text-13 text-ink-muted">Chưa từng khám với bạn trước lịch này.</p>}
      {open && history.isError && <p className="mt-2 text-13 text-danger">{errorMessage(history.error)}</p>}
      {open && (
        <ul className="mt-2 flex flex-col gap-2 text-sm">
          {history.data?.items.map((visit) => (
            <li key={visit.code} className="rounded-md bg-subtle p-3 wrap-break-word">
              <p className="font-medium">{formatDateTime(visit.starts_at)}</p>
              {visit.reason && <p>Lý do: {visit.reason}</p>}
              {visit.result?.diagnosis && <p>Chẩn đoán: {visit.result.diagnosis}</p>}
              {visit.result && visit.result.prescription.length > 0 && <p>Thuốc: {visit.result.prescription.map((drug) => `${drug.name} ${drug.dose}`).join(", ")}</p>}
              {visit.services.length > 0 && <p>Dịch vụ: {visit.services.map((line) => line.name).join(", ")}</p>}
              {visit.doctor_note && <p className="whitespace-pre-line text-ink-muted">Ghi chú: {visit.doctor_note}</p>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
