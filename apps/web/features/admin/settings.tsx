"use client";

import { Bot, CalendarClock, CircleCheck, KeyRound, Mail, Save, Settings as SettingsIcon, Undo2 } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type ReactNode } from "react";
import { PageHeader } from "@/components/layout/page-header";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Switch } from "@/components/ui/choice";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/states";
import { toast } from "@/components/ui/toast";
import { api, type ApiResponse } from "@/lib/api/client";
import type { Schema } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { errorMessage, fieldErrors } from "@/lib/errors";
import { formatDateTime, formatNumber } from "@/lib/format";
import { Outbox } from "./outbox";
import { ADMIN_KEY, formatUsd } from "./shared";

type SettingsData = ApiResponse<"get", "/admin/settings">;
type SettingsPatch = Schema<"SettingsUpdate">;
type Value = string | boolean;
type Draft = Record<string, Value>;

interface NumberField {
  name: string;
  label: string;
  min: number;
  max: number;
  decimal?: boolean;
}

// Khoảng giá trị theo schema của PUT /admin/settings.
const bookingFields: NumberField[] = [
  { name: "hold_minutes", label: "Thời gian giữ chỗ (phút)", min: 1, max: 60 },
  { name: "book_ahead_days", label: "Đặt trước tối đa (ngày)", min: 1, max: 90 },
  { name: "max_reschedules", label: "Số lần đổi lịch tối đa", min: 0, max: 10 },
  { name: "change_cancel_min_hours", label: "Hạn đổi, hủy trước giờ khám (giờ)", min: 0, max: 72 },
  { name: "no_show_after_minutes", label: "Tính vắng mặt sau (phút)", min: 5, max: 240 },
  { name: "review_window_days", label: "Hạn đánh giá sau khám (ngày)", min: 1, max: 365 },
  { name: "max_upcoming", label: "Số lịch sắp tới tối đa / tài khoản", min: 1, max: 20 },
  { name: "max_patient_profiles", label: "Số hồ sơ tối đa / tài khoản", min: 1, max: 20 },
  { name: "no_show_lock_count", label: "Khóa đặt lịch sau số lần vắng", min: 1, max: 20 },
  { name: "no_show_lock_window_days", label: "Đếm số lần vắng trong (ngày)", min: 1, max: 365 },
  { name: "no_show_lock_days", label: "Thời gian khóa đặt lịch (ngày)", min: 1, max: 365 },
];

const aiFields: NumberField[] = [
  { name: "monthly_budget_usd", label: "Giới hạn chi phí tháng (USD)", min: 0, max: 10_000, decimal: true },
  { name: "daily_budget_usd", label: "Giới hạn chi phí ngày (USD)", min: 0, max: 10_000, decimal: true },
  { name: "warn_percent", label: "Cảnh báo khi đạt (%)", min: 1, max: 100 },
  { name: "claude_turns_per_user_day", label: "Lượt Claude / người / ngày", min: 0, max: 1000 },
  { name: "retention_days", label: "Lưu nhật ký trò chuyện (ngày)", min: 1, max: 365 },
];

/** Tên từng cài đặt theo khóa "nhóm.tên", dùng chung với Nhật ký thao tác. */
export const settingLabels: Partial<Record<string, string>> = {
  ...Object.fromEntries(bookingFields.map(({ name, label }) => [`booking.${name}`, label])),
  ...Object.fromEntries(aiFields.map(({ name, label }) => [`ai.${name}`, label])),
  "ai.model": "Model",
  "ai.effort": "Mức suy nghĩ",
  "ai.allow_guest": "Cho khách chưa đăng nhập hỏi đáp",
  "ai.allow_booking": "Cho phép giữ chỗ qua trợ lý",
  "email.sender_name": "Tên người gửi",
  "email.reply_to": "Email trả lời",
};

const numberFields = new Map<string, NumberField>([...bookingFields.map((field) => [`booking.${field.name}`, field] as const), ...aiFields.map((field) => [`ai.${field.name}`, field] as const)]);

/** Trải cài đặt máy chủ thành "nhóm.tên" → giá trị trong ô nhập. */
function toDraft(data: SettingsData): Draft {
  const draft: Draft = {};
  for (const group of ["booking", "ai", "email"] as const) {
    for (const [name, value] of Object.entries(data[group])) {
      if (typeof value === "boolean") draft[`${group}.${name}`] = value;
      else if (!Array.isArray(value)) draft[`${group}.${name}`] = String(value).replace(".", numberFields.get(`${group}.${name}`)?.decimal ? "," : ".");
    }
  }
  return draft;
}

const toNumber = (value: Value) => Number(String(value).trim().replace(",", "."));

function checkNumber(field: NumberField, value: Value): string | null {
  const number = toNumber(value);
  if (String(value).trim() === "" || Number.isNaN(number) || (!field.decimal && !Number.isInteger(number))) return field.decimal ? "Nhập một số." : "Nhập số nguyên.";
  return number < field.min || number > field.max ? `Nhập từ ${formatNumber(field.min)} đến ${formatNumber(field.max)}.` : null;
}

export function Settings() {
  const query = useQuery({ queryKey: [...ADMIN_KEY, "settings"], queryFn: ({ signal }) => api.get("/admin/settings", { signal }), refetchOnWindowFocus: false });
  if (query.data) return <SettingsForm data={query.data} />;
  return (
    <>
      <PageHeader title="Cài đặt hệ thống" icon={SettingsIcon} tone="teal" />
      {query.isError ? (
        <ErrorState error={query.error} onRetry={() => void query.refetch()} retrying={query.isFetching} className="mt-6 rounded-16 border border-line bg-surface" />
      ) : (
        <LoadingRegion className="mt-6 grid grid-cols-1 gap-5 xl:grid-cols-2">
          <Skeleton className="h-[34rem] rounded-lg" />
          <Skeleton className="h-72 rounded-lg" />
        </LoadingRegion>
      )}
    </>
  );
}

function SettingsForm({ data }: { data: SettingsData }) {
  const client = useQueryClient();
  const [edits, setEdits] = useState<Draft>({});
  const saved = toDraft(data);
  const current = { ...saved, ...edits };
  const changed = Object.keys(edits).filter((key) => edits[key] !== saved[key]);

  const mutation = useMutation({
    mutationFn: () => {
      const body: Record<string, Record<string, unknown>> = {};
      for (const key of changed) {
        const [group = "", name = ""] = key.split(".");
        const value = current[key] ?? "";
        (body[group] ??= {})[name] = numberFields.has(key) ? toNumber(value) : typeof value === "string" ? value.trim() : value;
      }
      // Tên và kiểu trường lấy từ chính phản hồi GET nên khớp với schema của PUT.
      return api.put("/admin/settings", { body: body as SettingsPatch });
    },
    onSuccess: (next) => {
      client.setQueryData([...ADMIN_KEY, "settings"], next);
      void client.invalidateQueries({ queryKey: ["hospital"] });
      setEdits({});
      toast.success("Đã lưu cài đặt", { description: "Áp dụng ngay cho các lượt đặt lịch và trò chuyện mới." });
    },
  });

  const errors: Record<string, string | null | undefined> = { ...fieldErrors(mutation.error) };
  for (const key of changed) {
    const field = numberFields.get(key);
    const local = field && checkNumber(field, current[key] ?? "");
    if (local) errors[key] = local;
    if (key === "email.sender_name" && !String(current[key]).trim()) errors[key] = "Nhập tên người gửi.";
    if (key === "email.reply_to" && !/^\S+@\S+\.\S+$/.test(String(current[key]).trim())) errors[key] = "Nhập email hợp lệ.";
  }
  const invalid = changed.some((key) => errors[key]);
  const generalError = mutation.isError && Object.keys(fieldErrors(mutation.error)).length === 0;

  const set = (key: string, value: Value) => {
    if (mutation.isError) mutation.reset();
    setEdits((state) => ({ ...state, [key]: value }));
  };

  // Đóng tab khi còn thay đổi chưa lưu thì trình duyệt hỏi lại.
  const dirty = changed.length > 0;
  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  function numberInput(group: "booking" | "ai", field: NumberField) {
    const key = `${group}.${field.name}`;
    return (
      <Field key={key} label={field.label} error={errors[key]} className="justify-end">
        <Input
          inputMode={field.decimal ? "decimal" : "numeric"}
          data-testid={`setting-${field.name.replaceAll("_", "-")}`}
          value={String(current[key])}
          onChange={(event) => set(key, event.target.value)}
          className={cn(changed.includes(key) && !errors[key] && "border-primary-600 bg-primary-50")}
        />
      </Field>
    );
  }

  const { ai, email } = data;
  const used = ai.monthly_budget_usd > 0 ? (ai.month_cost_usd / ai.monthly_budget_usd) * 100 : 0;
  const nearLimit = used >= ai.warn_percent;

  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        if (dirty && !invalid) mutation.mutate();
      }}
    >
      <PageHeader
        title="Cài đặt hệ thống"
        icon={SettingsIcon}
        tone="teal"
        description={data.updated_at ? `Sửa lần cuối ${formatDateTime(data.updated_at)}` : "Đang dùng giá trị mặc định"}
        actions={
          <>
            {dirty && (
              <Button variant="ghost" disabled={mutation.isPending} onClick={() => setEdits({})}>
                <Undo2 aria-hidden />
                Bỏ {changed.length} thay đổi
              </Button>
            )}
            <Button type="submit" data-testid="settings-save" loading={mutation.isPending} disabled={!dirty || invalid}>
              {!mutation.isPending && <Save aria-hidden />}
              Lưu thay đổi
            </Button>
          </>
        }
      />
      {generalError && (
        <Alert tone="danger" className="mt-5">
          {errorMessage(mutation.error)}
        </Alert>
      )}

      <div className="mt-6 grid grid-cols-1 items-start gap-5 xl:grid-cols-2">
        <Section icon={CalendarClock} title="Quy tắc đặt lịch" description="Áp dụng cho web, trợ lý AI và quầy lễ tân">
          <div className="grid grid-cols-1 items-start gap-x-4 gap-y-5 sm:grid-cols-2">
            {bookingFields.map((field) => numberInput("booking", field))}
            <Field label="Độ dài một ca (phút)" hint="Cố định, không sửa được">
              <Input value={data.booking.slot_minutes} disabled readOnly />
            </Field>
          </div>
        </Section>

        <div className="flex flex-col gap-5">
          <Section icon={Mail} title="Email" description="Người gửi hiện trong thư xác nhận và thư nhắc lịch">
            <Alert tone={email.failed_7d > 0 ? "warning" : "success"} icon={email.failed_7d > 0 ? undefined : CircleCheck} className="mb-5">
              {formatNumber(email.sent_7d)} thư đã gửi và {formatNumber(email.failed_7d)} thư lỗi trong 7 ngày. Khi chưa bật gửi thư thật (SMTP), thư chỉ nằm trong hộp thư demo.
            </Alert>
            <div className="grid gap-5">
              <Field label="Tên người gửi" error={errors["email.sender_name"]}>
                <Input value={String(current["email.sender_name"])} maxLength={200} onChange={(event) => set("email.sender_name", event.target.value)} />
              </Field>
              <Field label="Email trả lời" error={errors["email.reply_to"]}>
                <Input type="email" icon={<Mail />} value={String(current["email.reply_to"])} onChange={(event) => set("email.reply_to", event.target.value)} />
              </Field>
            </div>
          </Section>

          <Card radius="lg" padding="none" className="overflow-hidden">
            <div className="bg-ai p-5 text-on-dark lg:p-6">
              <div className="flex items-start justify-between gap-4">
                <div>
                  <p className="text-sm text-on-dark-muted">Đã dùng tháng này</p>
                  <p className="mt-0.5 text-3xl font-semibold tabular-nums">{formatUsd(ai.month_cost_usd)}</p>
                </div>
                <span className="flex items-center gap-1.5 rounded-full bg-on-dark/15 px-3 py-1 text-13 font-medium">
                  <KeyRound aria-hidden className="size-3.5" />
                  {ai.has_api_key ? "Đã có khóa API" : "Chưa có khóa API"}
                </span>
              </div>
              <div className="relative mt-4">
                <div role="meter" aria-label="Ngân sách tháng đã dùng" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.min(100, Math.round(used))} className="h-2 overflow-hidden rounded-full bg-on-dark/20">
                  <div className={cn("h-full rounded-full", nearLimit ? "bg-accent-500" : "bg-teal-300")} style={{ width: `${Math.min(100, used)}%` }} />
                </div>
                <span aria-hidden className="absolute -top-1 h-4 w-0.5 rounded-full bg-on-dark" style={{ left: `${ai.warn_percent}%` }} />
              </div>
              <p className="mt-2.5 flex flex-wrap justify-between gap-x-4 text-13 text-on-dark-muted">
                <span>
                  {formatNumber(Math.round(used))}% của {formatNumber(ai.monthly_budget_usd)} USD
                </span>
                <span>Vạch trắng: mức cảnh báo {ai.warn_percent}%</span>
              </p>
            </div>
            <p className="px-5 py-3.5 text-sm text-ink-muted lg:px-6">
              {ai.has_api_key ? "Hết ngân sách ngày hoặc tháng thì trợ lý tự chuyển sang chế độ cơ bản." : "Trợ lý đang chạy chế độ cơ bản. Khóa API được đặt trong tệp cấu hình của máy chủ, không nhập ở đây."}
            </p>
          </Card>
        </div>
      </div>

      <Section icon={Bot} title="Trợ lý AI" description="Model mới chỉ áp dụng cho cuộc trò chuyện bắt đầu sau khi lưu" className="mt-5">
        <div className="grid grid-cols-1 gap-x-4 gap-y-5 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Model" error={errors["ai.model"]} className="justify-end">
            <Select value={String(current["ai.model"])} onValueChange={(value) => set("ai.model", value)} options={[...new Set([...ai.model_options, ai.model])].map((value) => ({ value, label: value }))} />
          </Field>
          <Field label="Mức suy nghĩ (effort)" error={errors["ai.effort"]} className="justify-end">
            <Select
              value={String(current["ai.effort"])}
              onValueChange={(value) => set("ai.effort", value)}
              options={[
                { value: "low", label: "Thấp" },
                { value: "medium", label: "Vừa" },
                { value: "high", label: "Cao" },
              ]}
            />
          </Field>
          {aiFields.map((field) => numberInput("ai", field))}
        </div>
        <div className="mt-6 grid grid-cols-1 gap-x-10 gap-y-4 border-t border-line pt-5 md:grid-cols-2">
          <Switch label="Cho khách chưa đăng nhập hỏi đáp" description="Tắt thì phải đăng nhập mới trò chuyện được" checked={current["ai.allow_guest"] === true} onCheckedChange={(value) => set("ai.allow_guest", value)} />
          <Switch label="Cho phép giữ chỗ qua trợ lý" description="Bệnh nhân vẫn phải tự bấm Xác nhận" checked={current["ai.allow_booking"] === true} onCheckedChange={(value) => set("ai.allow_booking", value)} />
        </div>
      </Section>
      <Outbox />
    </form>
  );
}

function Section({ icon: Icon, title, description, className, children }: { icon: typeof Mail; title: string; description: string; className?: string; children: ReactNode }) {
  return (
    <Card radius="lg" className={className}>
      <div className="mb-5 flex items-start gap-3">
        <span aria-hidden className="flex size-10 shrink-0 items-center justify-center rounded-md bg-teal-50 text-teal-700">
          <Icon className="size-5" />
        </span>
        <div>
          <h2 className="text-lg font-semibold">{title}</h2>
          <p className="text-13 text-ink-muted">{description}</p>
        </div>
      </div>
      {children}
    </Card>
  );
}
