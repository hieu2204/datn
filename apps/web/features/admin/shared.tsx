"use client";

import { Alert } from "@/components/ui/alert";
import type { AffectedAppointment, Schema } from "@/lib/api/types";
import { isApiError } from "@/lib/api/error";
import { formatDate, formatTime } from "@/lib/format";

export const ADMIN_KEY = ["admin"] as const;
export const DOCTORS_KEY = [...ADMIN_KEY, "doctors"];

export type AdminDoctor = Schema<"AdminDoctor">;
export type ShiftKey = Pick<Schema<"Shift">, "weekday" | "session">;

export const hasShift = (shifts: readonly ShiftKey[], weekday: number, session: ShiftKey["session"]) =>
  shifts.some((shift) => shift.weekday === weekday && shift.session === session);

const usdFormatter = new Intl.NumberFormat("vi-VN", { minimumFractionDigits: 2, maximumFractionDigits: 4 });

/** "0,99 USD"; số rất nhỏ giữ tới 4 chữ số để không hiện thành 0. */
export const formatUsd = (value: number) => `${usdFormatter.format(value >= 0.1 ? Math.round(value * 100) / 100 : value)} USD`;

/** Danh sách lịch bị ảnh hưởng đi kèm lỗi LEAVE_CONFLICT. */
export function conflictAppointments(error: unknown): AffectedAppointment[] | null {
  if (!isApiError(error, "LEAVE_CONFLICT") || !Array.isArray(error.details.appointments)) return null;
  return error.details.appointments as AffectedAppointment[];
}

/** Câu báo sau khi lưu một thay đổi làm lịch đã đặt không còn khám được. */
export const AFFECTED_SAVED = "Các lịch bị ảnh hưởng đã vào danh sách Cần xử lý của lễ tân. Người có tài khoản đã được báo qua email và thông báo.";

export function AffectedList({ items }: { items: readonly AffectedAppointment[] }) {
  return (
    <div data-testid="affected-appointments">
      <Alert tone="warning" title={`${items.length} lịch hẹn bị ảnh hưởng`}>
        Nếu vẫn lưu, hệ thống báo cho người có tài khoản và đưa các lịch này vào danh sách Cần xử lý để lễ tân gọi đổi giờ. Không lịch nào bị tự hủy.
      </Alert>
      {/* Danh sách dài phải cuộn được bằng bàn phím. */}
      <ul tabIndex={0} aria-label="Lịch hẹn bị ảnh hưởng" className="mt-3 max-h-64 divide-y divide-line overflow-y-auto rounded-md border border-line bg-surface">
        {items.map((item) => (
          <li key={item.code} className="flex items-center justify-between gap-4 px-4 py-2.5 text-sm">
            <span className="min-w-0">
              <span className="block truncate font-medium">{item.patient_name}</span>
              <span className="block text-13 text-ink-muted tabular-nums">
                {item.code} · {item.phone_masked ?? "Chưa có số điện thoại"}
              </span>
            </span>
            <span className="shrink-0 text-right tabular-nums">
              <span className="block font-semibold">{formatTime(item.starts_at)}</span>
              <span className="block text-13 text-ink-muted">{formatDate(item.starts_at)}</span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** "a, b\nc" thành ["a", "b", "c"] cho ô nhập danh sách. */
export const splitList = (value: string) =>
  value
    .split(/[,\n]/)
    .map((item) => item.trim())
    .filter(Boolean);
