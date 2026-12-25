/*
  Không có "use client" vì API client ở máy chủ cũng nhập tệp này; hook nằm ở lib/clock.ts.
  Giờ máy chủ phía trình duyệt. Mọi phản hồi có `server_now` (API client và SSE) tự cập nhật độ lệch,
  nên đếm ngược và "hôm nay" không phụ thuộc đồng hồ máy khách.
*/
let offsetMs: number | null = null;
let currentSecond: number | null = null;
let timer: ReturnType<typeof setInterval> | null = null;
const listeners = new Set<() => void>();

/** Giờ máy chủ (ms), hoặc null khi chưa nhận phản hồi nào có `server_now`. */
export function getServerNow(): number | null {
  return offsetMs === null ? null : Date.now() + offsetMs;
}

function tick() {
  const now = getServerNow();
  const next = now === null ? null : Math.floor(now / 1000) * 1000;
  if (next === currentSecond) return;
  currentSecond = next;
  listeners.forEach((listener) => listener());
}

export function syncServerClock(serverNow: string) {
  const parsed = Date.parse(serverNow);
  if (Number.isNaN(parsed)) return;
  offsetMs = parsed - Date.now();
  tick();
}

/** Tìm `server_now` ở gốc hoặc trong `hold` của phản hồi. */
export function syncServerClockFrom(payload: unknown) {
  if (typeof window === "undefined" || typeof payload !== "object" || payload === null) return;
  const { server_now: serverNow, hold } = payload as { server_now?: unknown; hold?: unknown };
  if (typeof serverNow === "string") syncServerClock(serverNow);
  else if (hold) syncServerClockFrom(hold);
}

export function subscribeServerClock(listener: () => void) {
  listeners.add(listener);
  timer ??= setInterval(tick, 250);
  return () => {
    listeners.delete(listener);
    if (listeners.size === 0 && timer) {
      clearInterval(timer);
      timer = null;
    }
  };
}

export const getServerSecond = () => currentSecond;
