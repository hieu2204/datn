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

/** Hủy hộ cần lý do nên đi riêng ở `CancelVisit`. */
export type StaffAction = Exclude<StaffAppointment["allowed_actions"][number], "cancel">;

/** Check-in, bắt đầu khám, lưu ghi chú, hoàn thành. Xong thao tác nào cũng làm mới số liệu của cả trang. */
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
        case "note":
          return api.put("/staff/appointments/{code}/note", { params, body: { doctor_note: note } });
        case "complete":
          return api.post("/staff/appointments/{code}/complete", { params, body: { doctor_note: note } });
      }
    },
    // Lỗi cũng làm mới: thường là do người khác vừa đổi trạng thái lịch.
    // Không chờ tải lại xong: nút bấm có thể đã biến mất và hàm báo kết quả sẽ không được gọi.
    onSettled: () => void client.invalidateQueries({ queryKey: STAFF_KEY }),
  });
}

/** `YYYY-MM-DD` hôm nay theo giờ máy chủ, null khi chưa nhận phản hồi nào. */
export function useToday(): string | null {
  const now = useServerNow();
  return now === null ? null : toDateStr(now);
}
