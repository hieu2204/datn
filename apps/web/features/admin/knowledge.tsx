"use client";

import { BookOpen, CircleCheck, CircleHelp, FilePlus2, Pencil, SearchCheck, Trash2 } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { KbStatusBadge } from "@/components/domain/status-badge";
import { PageHeader } from "@/components/layout/page-header";
import { Alert } from "@/components/ui/alert";
import { Badge, type BadgeTone } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { ConfirmDialog, Drawer } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Input, SearchInput, Textarea } from "@/components/ui/input";
import { Markdown } from "@/components/ui/markdown";
import { Select } from "@/components/ui/select";
import { LoadingRegion, Skeleton, SkeletonText } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { DataTable } from "@/components/ui/table";
import { Tabs } from "@/components/ui/tabs";
import { toast } from "@/components/ui/toast";
import { fold } from "@/features/staff/doctors-schedule";
import { api } from "@/lib/api/client";
import type { AiUse, KbKind, KbStatus, Schema } from "@/lib/api/types";
import { errorMessage, fieldErrors } from "@/lib/errors";
import { formatDate, formatDecimal } from "@/lib/format";
import { aiUseLabels, kbKindLabels, kbStatusLabels } from "@/lib/labels";
import { ADMIN_KEY } from "./shared";

type KbDetail = Schema<"KbDetail">;
type KbForm = Pick<KbDetail, "title" | "kind" | "status" | "ai_use" | "source_label" | "body_md">;

const KB_KEY = [...ADMIN_KEY, "kb"];
const useTones: Record<AiUse, BadgeTone> = { cite: "teal", cite_with_notice: "warning", link_only: "primary", none: "neutral" };

const toOptions = <T extends string>(labels: Record<T, string>) => (Object.keys(labels) as T[]).map((value) => ({ value, label: labels[value] }));

/** Đoạn hiện dạng chữ thường nên bỏ dấu in đậm của Markdown. */
const plain = (text: string) => text.replaceAll("**", "");

/** null: đóng · "new": tạo mới · còn lại: id tài liệu đang mở. */
type Opened = string | null;

export function Knowledge() {
  const [opened, setOpened] = useState<Opened>(null);
  const [name, setName] = useState("");
  const [kind, setKind] = useState<KbKind | "all">("all");
  const query = useQuery({ queryKey: KB_KEY, queryFn: ({ signal }) => api.get("/admin/kb", { signal }) });
  const rows = (query.data?.items ?? []).filter((item) => (kind === "all" || item.kind === kind) && fold(item.title).includes(fold(name.trim())));

  return (
    <>
      <PageHeader
        title="Kho tri thức"
        icon={BookOpen}
        tone="teal"
        description="Tài liệu mà trợ lý AI dùng để trả lời. Câu hỏi không có tài liệu phù hợp thì trợ lý nói không biết và đưa hotline."
        actions={
          <Button onClick={() => setOpened("new")}>
            <FilePlus2 aria-hidden />
            Thêm tài liệu
          </Button>
        }
      />
      <div className="mt-6 grid grid-cols-1 items-start gap-5 2xl:grid-cols-[minmax(0,1fr)_24rem]">
        <section aria-label="Danh sách tài liệu" className="min-w-0">
          <div className="mb-4 grid grid-cols-1 gap-3 sm:grid-cols-[minmax(0,1fr)_14rem]">
            <SearchInput aria-label="Lọc theo tên tài liệu" placeholder="Lọc theo tên tài liệu" value={name} onChange={(event) => setName(event.target.value)} />
            <Select<KbKind | "all"> aria-label="Loại tài liệu" value={kind} onValueChange={setKind} options={[{ value: "all", label: "Mọi loại" }, ...toOptions(kbKindLabels)]} />
          </div>
          {query.isError ? (
            <ErrorState error={query.error} onRetry={() => void query.refetch()} retrying={query.isFetching} className="rounded-16 border border-line bg-surface" />
          ) : (
            <DataTable
              caption="Tài liệu trong kho tri thức"
              loading={query.isPending}
              rows={rows}
              rowKey={(row) => row.id}
              columns={[
                {
                  key: "title",
                  header: "Tài liệu",
                  className: "min-w-56",
                  cell: (row) => (
                    <button type="button" onClick={() => setOpened(row.id)} className="touch-target rounded-sm text-left">
                      <span className="block font-medium text-ink underline-offset-4 hover:text-primary-700 hover:underline">{row.title}</span>
                      <span className="block text-13 text-ink-muted">
                        {kbKindLabels[row.kind]} · cập nhật {formatDate(row.updated_at)}
                      </span>
                    </button>
                  ),
                },
                { key: "chunks", header: "Đoạn", align: "right", cell: (row) => <span className="tabular-nums">{row.chunk_count}</span> },
                { key: "status", header: "Rà soát", cell: (row) => <KbStatusBadge status={row.status} /> },
                { key: "use", header: "Trợ lý dùng", cell: (row) => <Badge tone={useTones[row.ai_use]}>{aiUseLabels[row.ai_use]}</Badge> },
              ]}
              renderCard={(row) => (
                <button type="button" onClick={() => setOpened(row.id)} className="w-full rounded-16 border border-line bg-surface p-4 text-left shadow-xs">
                  <span className="block font-medium">{row.title}</span>
                  <span className="mt-0.5 block text-13 text-ink-muted">
                    {kbKindLabels[row.kind]} · {row.chunk_count} đoạn · cập nhật {formatDate(row.updated_at)}
                  </span>
                  <span className="mt-3 flex flex-wrap gap-2">
                    <KbStatusBadge status={row.status} />
                    <Badge tone={useTones[row.ai_use]}>{aiUseLabels[row.ai_use]}</Badge>
                  </span>
                </button>
              )}
              empty={<EmptyState icon={BookOpen} title={query.data?.items.length ? "Không có tài liệu phù hợp" : "Kho tri thức đang trống"} description={query.data?.items.length ? "Thử bỏ bớt bộ lọc." : "Thêm tài liệu để trợ lý có nguồn trả lời."} />}
            />
          )}
        </section>
        <SearchTester onOpen={setOpened} />
      </div>
      <Drawer open={opened !== null} onOpenChange={(open) => !open && setOpened(null)} title={opened === "new" ? "Thêm tài liệu" : "Tài liệu"} className="w-[min(46rem,100vw)]">
        {opened === "new" ? <DocumentForm key="new" document={null} onSaved={(saved) => setOpened(saved.id)} /> : opened && <DocumentView key={opened} id={opened} onDeleted={() => setOpened(null)} />}
      </Drawer>
    </>
  );
}

/** Gõ câu hỏi để xem trợ lý sẽ tìm thấy đoạn nào. */
function SearchTester({ onOpen }: { onOpen: (id: string) => void }) {
  const [draft, setDraft] = useState("");
  const mutation = useMutation({ mutationFn: (q: string) => api.post("/admin/kb/search", { body: { q } }) });
  const hits = mutation.data?.items;
  const answered = hits?.some((hit) => hit.answered);
  return (
    <Card radius="lg">
      <CardHeader title="Thử một câu hỏi" description="Xem trợ lý sẽ tìm thấy đoạn nào" action={<SearchCheck aria-hidden className="mt-1 size-5 text-teal-700" />} />
      <form
        className="flex gap-2.5"
        onSubmit={(event) => {
          event.preventDefault();
          if (draft.trim()) mutation.mutate(draft.trim());
        }}
      >
        <Input aria-label="Câu hỏi thử" placeholder="Khám trái tuyến có được BHYT không?" value={draft} maxLength={500} onChange={(event) => setDraft(event.target.value)} />
        <Button type="submit" variant="secondary" className="h-11 lg:h-11" loading={mutation.isPending} disabled={!draft.trim()}>
          Thử
        </Button>
      </form>
      <div aria-live="polite" className="mt-4">
        {mutation.isError && <Alert tone="danger">{errorMessage(mutation.error)}</Alert>}
        {hits && (
          <Alert tone={answered ? "success" : "warning"} icon={answered ? CircleCheck : CircleHelp}>
            {answered ? "Trợ lý trả lời được câu này." : "Chưa đủ khớp. Trợ lý sẽ nói không có thông tin và đưa hotline."}
          </Alert>
        )}
        {hits && hits.length > 0 && (
          <ul className="mt-3 flex flex-col gap-3">
            {hits.map((hit, index) => (
              <li key={`${hit.document_id}-${index}`} className="rounded-md border border-line p-4">
                <div className="flex items-start justify-between gap-3">
                  <button type="button" onClick={() => onOpen(hit.document_id)} className="rounded-sm text-left text-sm font-medium hover:text-primary-700 hover:underline">
                    {hit.title}
                  </button>
                  <Badge tone={hit.answered ? "success" : "neutral"} size="sm">
                    {formatDecimal(hit.score, 2)} điểm
                  </Badge>
                </div>
                {hit.heading && <p className="mt-0.5 text-13 text-ink-muted">{hit.heading}</p>}
                <p className="mt-2 line-clamp-4 text-13 wrap-break-word">{plain(hit.content)}</p>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Card>
  );
}

type Part = "content" | "chunks" | "edit";

function DocumentView({ id, onDeleted }: { id: string; onDeleted: () => void }) {
  const client = useQueryClient();
  const [part, setPart] = useState<Part>("content");
  const query = useQuery({ queryKey: [...KB_KEY, id], queryFn: ({ signal }) => api.get("/admin/kb/{document_id}", { params: { document_id: id }, signal }) });
  if (query.isPending) {
    return (
      <LoadingRegion className="p-6">
        <Skeleton className="h-8 w-2/3" />
        <SkeletonText lines={8} className="mt-6" />
      </LoadingRegion>
    );
  }
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  const document = query.data;
  return (
    <div className="p-5 sm:p-6">
      <h2 className="text-xl font-semibold">{document.title}</h2>
      <p className="mt-1 text-13 text-ink-muted">
        {kbKindLabels[document.kind]} · {document.source_label || "Chưa ghi nguồn"} · cập nhật {formatDate(document.updated_at)}
      </p>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <KbStatusBadge status={document.status} />
        <Badge tone={useTones[document.ai_use]}>{aiUseLabels[document.ai_use]}</Badge>
        <ConfirmDialog
          trigger={
            <Button variant="danger-outline" size="sm" className="ml-auto max-lg:h-11">
              <Trash2 aria-hidden />
              Xóa
            </Button>
          }
          title="Xóa tài liệu này?"
          description={`“${document.title}” và ${document.chunks.length} đoạn sẽ bị xóa hẳn. Trợ lý không còn dùng để trả lời.`}
          confirmLabel="Xóa tài liệu"
          tone="danger"
          onConfirm={async () => {
            await api.del("/admin/kb/{document_id}", { params: { document_id: id } });
            toast.success("Đã xóa tài liệu");
            onDeleted();
            void client.invalidateQueries({ queryKey: KB_KEY, exact: true });
          }}
        />
      </div>
      <Tabs<Part>
        aria-label="Phần của tài liệu"
        className="mt-4"
        value={part}
        onValueChange={setPart}
        items={[
          { value: "content", label: "Nội dung", content: <Markdown className="text-sm">{document.body_md}</Markdown> },
          {
            value: "chunks",
            label: "Đoạn",
            count: document.chunks.length,
            content: (
              <ol className="flex flex-col gap-3">
                {document.chunks.map((chunk) => (
                  <li key={chunk.id} className="rounded-md border border-line p-4">
                    <div className="flex items-start justify-between gap-3">
                      <p className="text-sm font-medium">{chunk.heading || "Không có tiêu đề"}</p>
                      <Badge tone={useTones[chunk.ai_use]} size="sm">
                        {aiUseLabels[chunk.ai_use]}
                      </Badge>
                    </div>
                    <p className="mt-2 text-13 whitespace-pre-line wrap-break-word text-ink-muted">{plain(chunk.content)}</p>
                  </li>
                ))}
              </ol>
            ),
          },
          { value: "edit", label: "Sửa", icon: <Pencil aria-hidden />, content: <DocumentForm key={document.updated_at} document={document} onSaved={() => setPart("content")} /> },
        ]}
      />
    </div>
  );
}

const blank: KbForm = { title: "", kind: "guide", status: "needs_check", ai_use: "cite_with_notice", source_label: "", body_md: "" };

function DocumentForm({ document, onSaved }: { document: KbDetail | null; onSaved: (saved: KbDetail) => void }) {
  const client = useQueryClient();
  const [form, setForm] = useState<KbForm>(() => {
    if (!document) return blank;
    const { title, kind, status, ai_use, source_label, body_md } = document;
    return { title, kind, status, ai_use, source_label, body_md };
  });
  const set = (patch: Partial<KbForm>) => setForm((current) => ({ ...current, ...patch }));
  const mutation = useMutation({
    mutationFn: (): Promise<KbDetail> => (document ? api.put("/admin/kb/{document_id}", { params: { document_id: document.id }, body: form }) : api.post("/admin/kb", { body: form })),
    onSuccess: (saved) => {
      client.setQueryData([...KB_KEY, saved.id], saved);
      void client.invalidateQueries({ queryKey: KB_KEY, exact: true });
      toast.success(document ? "Đã lưu tài liệu" : "Đã thêm tài liệu", { description: `Trợ lý dùng ngay ${saved.chunk_count} đoạn mới cắt.` });
      onSaved(saved);
    },
  });
  const fields = fieldErrors(mutation.error);
  return (
    <form
      className={document ? "flex flex-col gap-5" : "flex flex-col gap-5 p-5 sm:p-6"}
      onSubmit={(event) => {
        event.preventDefault();
        mutation.mutate();
      }}
    >
      <Field label="Tên tài liệu" required error={fields.title}>
        <Input value={form.title} maxLength={200} onChange={(event) => set({ title: event.target.value })} />
      </Field>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Field label="Loại">
          <Select<KbKind> value={form.kind} onValueChange={(kind) => set({ kind })} options={toOptions(kbKindLabels)} />
        </Field>
        <Field label="Rà soát">
          <Select<KbStatus> value={form.status} onValueChange={(status) => set({ status })} options={toOptions(kbStatusLabels)} />
        </Field>
        <Field label="Trợ lý được dùng thế nào">
          <Select<AiUse> value={form.ai_use} onValueChange={(ai_use) => set({ ai_use })} options={toOptions(aiUseLabels)} />
        </Field>
        <Field label="Nguồn" error={fields.source_label}>
          <Input value={form.source_label} maxLength={300} placeholder="Ví dụ: Phòng Kế hoạch tổng hợp" onChange={(event) => set({ source_label: event.target.value })} />
        </Field>
      </div>
      <Field label="Nội dung (Markdown)" required error={fields.body_md} hint="Mỗi đề mục ## thành một đoạn riêng để trợ lý trích dẫn.">
        <Textarea rows={16} value={form.body_md} maxLength={100_000} onChange={(event) => set({ body_md: event.target.value })} />
      </Field>
      {mutation.isError && Object.keys(fields).length === 0 && <Alert tone="danger">{errorMessage(mutation.error)}</Alert>}
      <Button type="submit" loading={mutation.isPending} disabled={!form.title.trim() || !form.body_md.trim()}>
        {document ? "Lưu tài liệu" : "Thêm tài liệu"}
      </Button>
    </form>
  );
}
