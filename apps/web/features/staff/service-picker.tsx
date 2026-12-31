"use client";

import { useQuery } from "@tanstack/react-query";
import { X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Select } from "@/components/ui/select";
import { api } from "@/lib/api/client";
import type { StaffAppointment } from "@/lib/api/types";
import { errorMessage } from "@/lib/errors";
import { useSaveServices } from "./queries";

/** Phí khám đã tính riêng theo lịch hẹn. */
const EXAM_GROUP = "Khám bệnh";

/** Bác sĩ ghi dịch vụ đã làm; chọn hay bỏ là lưu ngay, để lễ tân thấy khi lập phiếu. */
export function ServicePicker({ appointment, onTouch }: { appointment: StaffAppointment; onTouch: () => void }) {
  const catalog = useQuery({
    queryKey: ["services"],
    queryFn: ({ signal }) => api.get("/services", { signal }),
    staleTime: 10 * 60_000,
    enabled: appointment.can_edit_services,
  });
  const save = useSaveServices();
  const chosen = appointment.services;
  const taken = new Set(chosen.map((line) => line.service_code));
  const options = (catalog.data?.groups ?? [])
    .filter((group) => group.name !== EXAM_GROUP)
    .flatMap((group) => group.items)
    .filter((item) => !taken.has(item.code))
    .map((item) => ({ value: item.code, label: item.name }));

  function put(items: { service_code: string; quantity: number }[]) {
    onTouch();
    save.mutate({ code: appointment.code, items });
  }
  const current = chosen.map((line) => ({ service_code: line.service_code ?? "", quantity: line.quantity }));

  if (!appointment.can_edit_services && chosen.length === 0) return null;
  return (
    <div className="mt-4" data-testid="service-picker">
      {appointment.can_edit_services ? (
        <Field label="Dịch vụ đã làm" hint="Lễ tân thu phí theo danh sách này.">
          <Select
            options={options}
            value={null}
            placeholder="Thêm dịch vụ"
            disabled={save.isPending || catalog.isPending}
            onValueChange={(code) => put([...current, { service_code: code, quantity: 1 }])}
          />
        </Field>
      ) : (
        <p className="text-13 text-ink-muted">Dịch vụ đã làm</p>
      )}
      {chosen.length > 0 && (
        <ul className="mt-2 flex flex-col gap-1.5 text-sm">
          {chosen.map((line) => (
            <li key={line.service_code} className="flex items-center justify-between gap-2 rounded-md bg-subtle py-1 pr-1 pl-3">
              <span className="min-w-0 wrap-break-word">{line.name}</span>
              {appointment.can_edit_services && (
                <Button
                  size="sm"
                  variant="secondary"
                  aria-label={`Bỏ ${line.name}`}
                  disabled={save.isPending}
                  onClick={() => put(current.filter((item) => item.service_code !== line.service_code))}
                >
                  <X aria-hidden />
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
      {save.isError && (
        <p role="alert" className="mt-1.5 text-13 font-medium text-danger">
          {errorMessage(save.error)}
        </p>
      )}
    </div>
  );
}
