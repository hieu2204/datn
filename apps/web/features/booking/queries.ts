"use client";

import { queryOptions, useMutation, useQueries, useQuery, useQueryClient, type Query } from "@tanstack/react-query";
import { useSyncExternalStore } from "react";
import { api, type ApiResponse } from "@/lib/api/client";
import type { Day, Schema, Slot } from "@/lib/api/types";
import { addDays, diffDays } from "@/lib/format";
import { useMe } from "@/lib/session";

export type DoctorSlots = ApiResponse<"get", "/doctors/{doctor_id}/slots">;
export type HoldRequest = Schema<"HoldIn">;

export const HOLD_KEY = ["holds", "current"] as const;
export const PATIENTS_KEY = ["patients"] as const;
export const WINDOW_DAYS = 7;

const CATALOG_STALE = 5 * 60_000;
const SLOT_REFRESH = 30_000;

/** ISO theo cách API trả về: "2026-12-23T09:00:00+07:00". */
export const vnIso = (date: string, time: string) => `${date}T${time}:00+07:00`;

/** Chính sách sống đọc từ `settings`; đang tải hoặc lỗi thì là undefined và nơi dùng tự ẩn câu có số. */
export function useHospital() {
  return useQuery({ queryKey: ["hospital"], queryFn: ({ signal }) => api.get("/hospital", { signal }), staleTime: CATALOG_STALE }).data;
}

export const departmentsQuery = (q: string) =>
  queryOptions({
    queryKey: ["departments", { q }],
    queryFn: ({ signal }) => api.get("/departments", { query: { q }, signal }),
    staleTime: CATALOG_STALE,
    placeholderData: (previous) => previous,
  });

export function useDepartmentDoctors(departmentId: string | null) {
  return useQuery({
    queryKey: ["doctors", "by-department", departmentId],
    queryFn: ({ signal }) => api.get("/doctors", { query: { department_id: departmentId ?? "", sort: "earliest", page_size: 50 }, signal }),
    enabled: departmentId !== null,
  });
}

export function useDoctor(doctorId: string | null) {
  return useQuery({
    queryKey: ["doctors", doctorId, "detail"],
    queryFn: ({ signal }) => api.get("/doctors/{doctor_id}", { params: { doctor_id: doctorId ?? "" }, signal }),
    enabled: doctorId !== null,
    staleTime: CATALOG_STALE,
  });
}

export const isSlotsQuery = ({ queryKey }: Query) => queryKey[0] === "doctors" && queryKey[2] === "slots";

/** Lịch 7 ngày của một hoặc nhiều bác sĩ. `from` null = từ hôm nay theo giờ máy chủ. */
export function useDoctorSlots(doctorIds: readonly string[], from: string | null) {
  return useQueries({
    queries: doctorIds.map((id) => ({
      queryKey: ["doctors", id, "slots", from ?? "today"],
      queryFn: ({ signal }: { signal: AbortSignal }) =>
        api.get("/doctors/{doctor_id}/slots", {
          params: { doctor_id: id },
          query: from ? { from, to: addDays(from, WINDOW_DAYS - 1) } : {},
          signal,
        }),
      staleTime: 10_000,
      refetchInterval: SLOT_REFRESH,
    })),
    combine: (results) => ({
      data: results.flatMap(({ data }) => (data ? [data] : [])),
      isPending: results.some(({ isPending }) => isPending),
      // Một bác sĩ lỗi thì vẫn hiện giờ của các bác sĩ còn lại.
      error: results.length > 0 && results.every(({ isLoadingError }) => isLoadingError) ? results[0]?.error : null,
      isFetching: results.some(({ isFetching }) => isFetching),
      refetch: () => results.forEach((result) => void result.refetch()),
    }),
  });
}

const slotRank = (slot: Slot) => (slot.held_by_me ? 4 : { available: 3, held: 2, booked: 1, past: 0 }[slot.status]);

/** Gộp lịch nhiều bác sĩ cùng khoa: một giờ còn trống khi ít nhất một bác sĩ còn trống. */
export function mergeSlots(schedules: readonly DoctorSlots[]): { days: Day[]; doctorOf: (startsAt: string) => string | null } {
  const owners = new Map<string, string>();
  const best = new Map<string, Slot>();
  const byDate = new Map<string, Day[]>();
  for (const { doctor, days } of schedules) {
    for (const day of days) {
      byDate.set(day.date, [...(byDate.get(day.date) ?? []), day]);
      for (const slot of day.slots) {
        const current = best.get(slot.starts_at);
        if (current && slotRank(current) >= slotRank(slot)) continue;
        best.set(slot.starts_at, slot);
        owners.set(slot.starts_at, doctor.id);
      }
    }
  }
  const days = [...byDate.values()].flatMap((group) => {
    const base = group.find(({ status }) => status === "open") ?? group.find(({ status }) => status === "full") ?? group.find(({ status }) => status === "past") ?? group[0];
    if (!base) return [];
    const times = [...new Set(group.flatMap(({ slots }) => slots.map(({ starts_at }) => starts_at)))].sort();
    const slots = times.flatMap((time) => best.get(time) ?? []);
    return [{ ...base, slots, available_count: slots.filter(({ status }) => status === "available").length }];
  });
  return { days: days.sort((a, b) => a.date.localeCompare(b.date)), doctorOf: (startsAt) => owners.get(startsAt) ?? null };
}

/** Cửa sổ 7 ngày chứa `date`, tính từ hôm nay. */
export const weekOf = (today: string, date: string) => Math.max(0, Math.floor(diffDays(today, date) / WINDOW_DAYS));

export interface WantedSlot {
  /** `gone`: đã có người lấy, đã qua, hoặc bác sĩ không còn khám giờ đó. */
  status: "unknown" | "open" | "gone";
  doctorId: string | null;
}

/** Giờ ghi trên đường dẫn còn đặt được không, và của bác sĩ nào. Dùng chung dữ liệu với lưới giờ. */
export function useWantedSlot(doctorIds: readonly string[], date: string | null, time: string | null): WantedSlot {
  const ids = date && time ? doctorIds : [];
  const firstWeek = useDoctorSlots(ids, null);
  const today = firstWeek.data[0]?.days[0]?.date;
  const week = today && date ? weekOf(today, date) : 0;
  const from = today && week > 0 ? addDays(today, week * WINDOW_DAYS) : null;
  const laterWeek = useDoctorSlots(from ? ids : [], from);
  const view = from ? laterWeek : firstWeek;
  if (!date || !time || ids.length === 0) return { status: "unknown", doctorId: null };

  const { days, doctorOf } = mergeSlots(view.data);
  const startsAt = vnIso(date, time);
  const slot = days.find((day) => day.date === date)?.slots.find(({ starts_at: at }) => at === startsAt);
  if (slot && (slot.held_by_me || slot.status === "available")) return { status: "open", doctorId: doctorOf(startsAt) };
  // Còn bác sĩ chưa tải xong hoặc tải lỗi thì chưa kết luận được là hết giờ.
  return { status: view.isPending || view.data.length < ids.length ? "unknown" : "gone", doctorId: null };
}

/** Giữ chỗ hiện tại của tài khoản. Lúc hết giờ dữ liệu vẫn còn để màn hình mời giữ lại. */
export function useCurrentHold() {
  const { me } = useMe();
  return useQuery({
    queryKey: HOLD_KEY,
    queryFn: ({ signal }) => api.get("/holds/current", { signal }),
    enabled: me?.role === "patient",
    staleTime: Infinity,
    refetchOnMount: "always",
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });
}

export function useCreateHold() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: HoldRequest) => api.post("/holds", { body }),
    onSuccess: async (hold) => {
      // Ngay sau đăng nhập, GET /holds/current có thể đang bay với câu trả lời cũ: bỏ nó trước khi ghi.
      await client.cancelQueries({ queryKey: HOLD_KEY });
      client.setQueryData(HOLD_KEY, { hold, server_now: hold.server_now });
    },
    onSettled: () => void client.invalidateQueries({ predicate: isSlotsQuery }),
  });
}

export function useReleaseHold() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (holdId: string) => api.del("/holds/{hold_id}", { params: { hold_id: holdId } }),
    onSuccess: () => client.setQueryData<ApiResponse<"get", "/holds/current">>(HOLD_KEY, (old) => old && { ...old, hold: null }),
    onSettled: () => void client.invalidateQueries({ predicate: isSlotsQuery }),
  });
}

export function usePatients() {
  const { me } = useMe();
  return useQuery({
    queryKey: PATIENTS_KEY,
    queryFn: ({ signal }) => api.get("/patients", { signal }),
    enabled: me?.role === "patient",
  });
}

/** Sau khi tạo hoặc đổi lịch: số đếm, danh sách và giờ trống đều cũ. */
export function useRefreshAfterBooking() {
  const client = useQueryClient();
  return () => {
    client.setQueryData<ApiResponse<"get", "/holds/current">>(HOLD_KEY, (old) => old && { ...old, hold: null });
    void client.invalidateQueries({ queryKey: ["me"] });
    // Chỉ đánh dấu cũ: tải lại ngay sẽ vẽ lại màn hiện tại (ví dụ "không đổi được nữa") trước khi kịp chuyển trang.
    for (const key of ["appointments", "patients", "notifications"]) void client.invalidateQueries({ queryKey: [key], refetchType: "none" });
    void client.invalidateQueries({ predicate: isSlotsQuery });
  };
}

const desktop = "(min-width: 64rem)";
function subscribeDesktop(listener: () => void) {
  const media = window.matchMedia(desktop);
  media.addEventListener("change", listener);
  return () => media.removeEventListener("change", listener);
}

/** Chỉ dùng cho khối phải tồn tại đúng một bản trong DOM (đồng hồ giữ chỗ); còn lại dùng lớp `lg:`. */
export const useIsDesktop = () =>
  useSyncExternalStore(
    subscribeDesktop,
    () => window.matchMedia(desktop).matches,
    () => false,
  );
