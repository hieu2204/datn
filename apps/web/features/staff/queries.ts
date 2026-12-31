"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type ApiResponse } from "@/lib/api/client";
import type { AppointmentStatus, StaffAppointment } from "@/lib/api/types";
import { useServerNow } from "@/lib/clock";
import { toDateStr } from "@/lib/format";

/** Mọi truy vấn của nhân viên bắt đầu bằng "staff" để làm mới một lượt sau mỗi thao tác. */
export const STAFF_KEY = ["staff"] as const;

/** Bàn tiếp nhận có nhiều người cùng thao tác nên tự hỏi lại máy chủ. */
const LIVE_MS = 15_000;
export const ATTENTION_LIVE_MS = LIVE_MS;

export type DayFilter = { date?: string; status?: AppointmentStatus | null; page?: number; page_size?: number };

export function useDayAppointments(filter: DayFilter = {}) {
  return useQuery({
    queryKey: [...STAFF_KEY, "appointments", filter],
    queryFn: ({ signal }) => api.get("/staff/appointments", { query: filter, signal }),
    placeholderData: keepPreviousData,
    refetchInterval: LIVE_MS,
    staleTime: 5_000,
  });
}

/** Lịch cần gọi người bệnh để đổi hoặc hủy. Menu hỏi thưa, trang Cần xử lý hỏi dày hơn. */
export function useAttention({ enabled = true, intervalMs = 60_000 }: { enabled?: boolean; intervalMs?: number } = {}) {
  return useQuery({
    queryKey: [...STAFF_KEY, "attention"],
    queryFn: ({ signal }) => api.get("/staff/attention", { signal }),
    refetchInterval: intervalMs,
    staleTime: 5_000,
    enabled,
  });
}

export function useAppointmentSearch(q: string) {
  return useQuery({
    queryKey: [...STAFF_KEY, "search", q],
    queryFn: ({ signal }) => api.post("/staff/appointments/search", { body: { q }, signal }),
    enabled: q.length > 0,
    staleTime: 0,
    // Kết quả có dữ liệu bệnh nhân: bỏ khỏi bộ nhớ ngay khi rời trang.
    gcTime: 0,
  });
}

export function useQueue(enabled = true) {
  return useQuery({
    queryKey: [...STAFF_KEY, "queue"],
    queryFn: ({ signal }) => api.get("/staff/queue", { signal }),
    refetchInterval: LIVE_MS,
    staleTime: 5_000,
    enabled,
  });
}

export type QueueItem = ApiResponse<"get", "/staff/queue">["items"][number];

export function useDoctorsSchedule(date: string | null, departmentId: string | null) {
  return useQuery({
    queryKey: [...STAFF_KEY, "doctors-schedule", date, departmentId],
    queryFn: ({ signal }) => api.get("/staff/doctors-schedule", { query: { date, department_id: departmentId }, signal }),
    enabled: date !== null,
    placeholderData: keepPreviousData,
    refetchInterval: LIVE_MS,
    staleTime: 5_000,
  });
}

export type DoctorScheduleItem = ApiResponse<"get", "/staff/doctors-schedule">["items"][number];

export function usePatientSearch(q: string) {
  return useQuery({
    queryKey: [...STAFF_KEY, "patients", q],
    queryFn: ({ signal }) => api.post("/staff/patients/search", { body: { q }, signal }),
    enabled: q.length > 0,
    staleTime: 0,
    gcTime: 0,
  });
}

export function usePatientDetail(id: string | null) {
  return useQuery({
    queryKey: [...STAFF_KEY, "patient", id],
    queryFn: ({ signal }) => api.get("/staff/patients/{patient_id}", { params: { patient_id: id ?? "" }, signal }),
    enabled: id !== null,
    gcTime: 0,
  });
}

export function useDepartments() {
  return useQuery({
    queryKey: ["departments"],
    queryFn: ({ signal }) => api.get("/departments", { signal }),
    staleTime: 10 * 60_000,
  });
}

/** Chính sách đặt lịch đang áp dụng, đọc cùng chỗ với trang của bệnh nhân. */
export function useHospital() {
  return useQuery({
    queryKey: ["hospital"],
    queryFn: ({ signal }) => api.get("/hospital", { signal }),
    staleTime: 5 * 60_000,
  });
}

/** Hủy hộ, đổi giờ, sửa đánh vắng cần lý do nên đi riêng ở `CancelVisit`, `RescheduleVisit`, `FixNoShow`; ghi chú tự lưu ở `note-drafts`. */
export type StaffAction = Exclude<StaffAppointment["allowed_actions"][number], "cancel" | "reschedule" | "note" | "restore_arrival" | "excuse_no_show">;

/** Check-in, bắt đầu khám, hoàn thành. Xong thao tác nào cũng làm mới số liệu của cả trang. */
export function useStaffAction() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ action, code, note = "" }: { action: StaffAction; code: string; note?: string }): Promise<StaffAppointment> => {
      const params = { code };
      switch (action) {
        case "check_in":
          return api.post("/staff/check-in", { body: { code } });
        case "start":
          return api.post("/staff/appointments/{code}/start", { params });
        case "complete":
          return api.post("/staff/appointments/{code}/complete", { params, body: { doctor_note: note } });
      }
    },
    // Lỗi cũng làm mới: thường là do người khác vừa đổi trạng thái lịch.
    // Không chờ tải lại xong: nút bấm có thể đã biến mất và hàm báo kết quả sẽ không được gọi.
    onSettled: () => void client.invalidateQueries({ queryKey: STAFF_KEY }),
  });
}

export function useSaveServices() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ code, items }: { code: string; items: { service_code: string; quantity: number }[] }) =>
      api.put("/staff/appointments/{code}/services", { params: { code }, body: { items } }),
    // Chờ tải lại xong mới cho chọn tiếp, không thì lần sau ghi đè mất dịch vụ vừa thêm.
    onSettled: () => client.invalidateQueries({ queryKey: STAFF_KEY }),
  });
}

export function useBilling(unpaid: boolean) {
  return useQuery({
    queryKey: [...STAFF_KEY, "billing", unpaid],
    queryFn: ({ signal }) => api.get("/staff/payments", { query: { unpaid }, signal }),
    refetchInterval: 5_000,
  });
}

export function useReceipt(code: string) {
  return useQuery({
    queryKey: [...STAFF_KEY, "receipt", code],
    queryFn: ({ signal }) => api.get("/staff/appointments/{code}/payment", { params: { code }, signal }),
    refetchInterval: 5_000,
  });
}

/** `YYYY-MM-DD` hôm nay theo giờ máy chủ, null khi chưa nhận phản hồi nào. */
export function useToday(): string | null {
  const now = useServerNow();
  return now === null ? null : toDateStr(now);
}
