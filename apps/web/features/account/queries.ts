"use client";

import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import { useMe } from "@/lib/session";

export type AppointmentTab = "upcoming" | "completed" | "cancelled";

/* Khóa cache bắt đầu bằng tên tài nguyên để các gói khác làm mới được bằng một khóa gốc. */
export const APPOINTMENTS_KEY = ["appointments"] as const;
export const NOTIFICATIONS_KEY = ["notifications"] as const;
export const PAGE_SIZE = 10;

export const appointmentKey = (code: string) => [...APPOINTMENTS_KEY, "detail", code] as const;

function useIsPatient() {
  return useMe().me?.role === "patient";
}

export function useAppointments(tab: AppointmentTab, page = 1, pageSize = PAGE_SIZE) {
  return useQuery({
    queryKey: [...APPOINTMENTS_KEY, tab, page, pageSize],
    queryFn: ({ signal }) => api.get("/appointments", { query: { tab, page, page_size: pageSize }, signal }),
    placeholderData: keepPreviousData,
    enabled: useIsPatient(),
  });
}

export function useAppointment(code: string) {
  return useQuery({
    queryKey: appointmentKey(code),
    queryFn: ({ signal }) => api.get("/appointments/{code}", { params: { code }, signal }),
    enabled: useIsPatient(),
  });
}

export function useNotifications(page = 1, pageSize = PAGE_SIZE) {
  return useQuery({
    queryKey: [...NOTIFICATIONS_KEY, page, pageSize],
    queryFn: ({ signal }) => api.get("/notifications", { query: { page, page_size: pageSize }, signal }),
    placeholderData: keepPreviousData,
    enabled: useIsPatient(),
  });
}

/** Sau khi hủy hoặc đánh giá: danh sách, chi tiết, số lịch sắp tới của hồ sơ và thông báo đều cũ. */
export function useRefreshAppointments() {
  const client = useQueryClient();
  return () => Promise.all([APPOINTMENTS_KEY, NOTIFICATIONS_KEY, ["patients"], ["me"]].map((queryKey) => client.invalidateQueries({ queryKey })));
}
