"use client";

import { CalendarHeart, Trash2 } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { DateTile } from "@/components/domain/appointment";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { DatePicker } from "@/components/ui/calendar";
import { Card, CardHeader } from "@/components/ui/card";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { toast } from "@/components/ui/toast";
import { useBookingWindow } from "@/features/staff/doctors-schedule";
import { api } from "@/lib/api/client";
import { errorMessage, fieldErrors } from "@/lib/errors";
import { formatDate, formatWeekday } from "@/lib/format";
import { ADMIN_KEY, AFFECTED_SAVED } from "./shared";

const HOLIDAYS_KEY = [...ADMIN_KEY, "holidays"];

export function Holidays() {
  const client = useQueryClient();
  const { today } = useBookingWindow();
  const query = useQuery({ queryKey: HOLIDAYS_KEY, queryFn: ({ signal }) => api.get("/admin/holidays", { signal }) });
  const [date, setDate] = useState<string | null>(null);
  const [name, setName] = useState("");
  const mutation = useMutation({
    mutationFn: () => api.post("/admin/holidays", { body: { date: date ?? "", name: name.trim() } }),
    onSuccess: (created) => {
      if (created.affected_count > 0) toast.warning(`Đã thêm ngày lễ. Có ${created.affected_count} lịch hẹn trùng ngày`, { description: AFFECTED_SAVED });
      else toast.success("Đã thêm ngày lễ");
      setDate(null);
      setName("");
      void client.invalidateQueries({ queryKey: HOLIDAYS_KEY });
    },
  });
  const fields = fieldErrors(mutation.error);
  const taken = query.data?.items.map((item) => item.date) ?? [];

  return (
    <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-[minmax(0,1fr)_22rem]">
      {query.isPending ? (
        <LoadingRegion>
          <Skeleton className="h-64 rounded-lg" />
        </LoadingRegion>
      ) : query.isError ? (
        <ErrorState error={query.error} onRetry={() => void query.refetch()} className="rounded-lg border border-line bg-surface" />
      ) : query.data.items.length === 0 ? (
        <EmptyState icon={CalendarHeart} title="Chưa có ngày lễ" description="Ngày lễ đóng toàn bộ lịch khám của bệnh viện." className="rounded-lg border border-line bg-surface" />
      ) : (
        <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {query.data.items.map((holiday) => (
            <li key={holiday.date} className="flex items-center gap-4 rounded-16 border border-line bg-surface p-3.5 shadow-xs">
              <DateTile value={holiday.date} className="size-16" />
              <span className="min-w-0 flex-1">
                <span className="block font-medium">{holiday.name}</span>
                <span className="block text-13 text-ink-muted">
                  {formatWeekday(holiday.date)}, {formatDate(holiday.date)}
                </span>
              </span>
              <ConfirmDialog
                trigger={
                  <Button variant="ghost" size="icon-sm" aria-label={`Xóa ngày lễ ${holiday.name}`} className="text-danger">
                    <Trash2 aria-hidden />
                  </Button>
                }
                title={`Xóa “${holiday.name}”?`}
                description={`Ngày ${formatDate(holiday.date)} sẽ mở lịch khám theo ca của từng bác sĩ.`}
                confirmLabel="Xóa ngày lễ"
                tone="danger"
                onConfirm={async () => {
                  await api.del("/admin/holidays/{date}", { params: { date: holiday.date } });
                  void client.invalidateQueries({ queryKey: HOLIDAYS_KEY });
                }}
              />
            </li>
          ))}
        </ul>
      )}
      <Card radius="lg" asChild>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            if (date && name.trim()) mutation.mutate();
          }}
        >
          <CardHeader title="Thêm ngày lễ" description="Cả bệnh viện nghỉ, không nhận lịch mới. Người đã đặt lịch ngày này được báo và chuyển vào danh sách Cần xử lý." />
          <div className="flex flex-col gap-4">
            <Field label="Ngày" required error={fields.date}>
              <DatePicker value={date} today={today ?? ""} min={today ?? undefined} disabled={!today} disabledReason={(day) => (taken.includes(day) ? "Đã có ngày lễ" : null)} onChange={setDate} />
            </Field>
            <Field label="Tên ngày lễ" required error={fields.name}>
              <Input value={name} maxLength={200} placeholder="Ví dụ: Giải phóng miền Nam" onChange={(event) => setName(event.target.value)} />
            </Field>
            {mutation.isError && Object.keys(fields).length === 0 && <Alert tone="danger">{errorMessage(mutation.error)}</Alert>}
            <Button type="submit" loading={mutation.isPending} disabled={!date || !name.trim()}>
              Thêm ngày lễ
            </Button>
          </div>
        </form>
      </Card>
    </div>
  );
}
