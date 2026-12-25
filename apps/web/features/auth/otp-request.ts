"use client";

import { useCallback, useEffect, useRef, useSyncExternalStore } from "react";
import type { OtpPurpose, Schema } from "@/lib/api/types";

/*
  Yêu cầu mã đang chờ xác thực. Giữ ở sessionStorage: tải lại trang không mất, đóng tab là hết,
  và email không nằm trên URL hay lịch sử duyệt web.
*/
export interface OtpRequest {
  email: string;
  purpose: OtpPurpose;
  remember: boolean;
  /** Mốc ms theo đồng hồ của máy này, tính từ số giây API trả về. */
  expiresAt: number;
  resendAt: number;
}

const REQUEST_KEY = "antam-otp";
const RESET_KEY = "antam-reset-token";
const CHANGED = "antam-otp-changed";

export const purposeSlugs: Record<OtpPurpose, string> = { register: "dang-ky", login: "dang-nhap", reset: "dat-lai-mat-khau" };

/** Đường dẫn trang nhập mã; `next` là nơi quay về sau khi đăng nhập. */
export function otpPath(purpose: OtpPurpose, next?: string | null): string {
  const query = new URLSearchParams({ "muc-dich": purposeSlugs[purpose], ...(next && { next }) });
  return `/xac-thuc-otp?${query}`;
}

function write(key: string, value: string | null) {
  if (value === null) sessionStorage.removeItem(key);
  else sessionStorage.setItem(key, value);
  window.dispatchEvent(new Event(CHANGED));
}

export function saveOtpRequest(sent: Schema<"OtpSent">, purpose: OtpPurpose, remember = false) {
  const now = Date.now();
  const request: OtpRequest = { email: sent.email, purpose, remember, expiresAt: now + sent.expires_in * 1000, resendAt: now + sent.resend_after * 1000 };
  write(REQUEST_KEY, JSON.stringify(request));
}

export const clearOtpRequest = () => write(REQUEST_KEY, null);
export const saveResetToken = (token: string) => write(RESET_KEY, token);
export const clearResetToken = () => write(RESET_KEY, null);

function subscribe(listener: () => void) {
  window.addEventListener(CHANGED, listener);
  return () => window.removeEventListener(CHANGED, listener);
}

/** undefined: đang dựng ở máy chủ, chưa biết; null: không có. */
function useStored(key: string): string | null | undefined {
  return useSyncExternalStore(
    subscribe,
    () => sessionStorage.getItem(key),
    () => undefined,
  );
}

export function useOtpRequest(): OtpRequest | null | undefined {
  const raw = useStored(REQUEST_KEY);
  return raw ? (JSON.parse(raw) as OtpRequest) : raw === undefined ? undefined : null;
}

export const useResetToken = () => useStored(RESET_KEY);

function subscribeSecond(listener: () => void) {
  const timer = setInterval(listener, 1000);
  return () => clearInterval(timer);
}

/** Số giây còn lại tới một mốc. OTP dùng giờ thật nên đếm theo đồng hồ máy, không theo giờ demo. */
export function useSecondsLeft(until: number): number {
  return useSyncExternalStore(
    subscribeSecond,
    () => Math.max(0, Math.ceil((until - Date.now()) / 1000)),
    () => 0,
  );
}

/**
 * Dọn sessionStorage khi rời trang, chỉ sau khi đã xong việc. Dọn ngay lúc xong sẽ làm biểu mẫu nháy sang
 * màn "chưa có mã" trong lúc chờ chuyển trang.
 */
export function useClearWhenDone(clear: () => void) {
  const done = useRef(false);
  useEffect(
    () => () => {
      if (done.current) clear();
    },
    [clear],
  );
  return useCallback(() => {
    done.current = true;
  }, []);
}
