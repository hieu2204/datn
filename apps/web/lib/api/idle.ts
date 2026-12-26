/*
  Yêu cầu tự hỏi lại mỗi 15 giây không được tính là nhân viên còn ngồi máy, nếu không phiên chẳng bao giờ hết hạn.
  Khung nhân viên bật bộ theo dõi; nơi không bật (trang bệnh nhân, máy chủ) thì không bao giờ coi là rảnh.
*/
export const IDLE_AFTER_MS = 2 * 60_000;

const EVENTS = ["keydown", "pointerdown", "pointermove", "touchstart", "wheel"] as const;

let users = 0;
let lastActivity = 0;

const markActive = () => {
  lastActivity = Date.now();
};

/** Bật theo dõi, trả về hàm tắt. Gọi nhiều lần vẫn chỉ có một bộ lắng nghe. */
export function trackActivity(): () => void {
  if (typeof window === "undefined") return () => undefined;
  users += 1;
  if (users === 1) {
    markActive();
    for (const name of EVENTS) window.addEventListener(name, markActive, { capture: true, passive: true });
  }
  let stopped = false;
  return () => {
    if (stopped) return;
    stopped = true;
    users -= 1;
    if (users === 0) for (const name of EVENTS) window.removeEventListener(name, markActive, { capture: true });
  };
}

/** Gắn `X-User-Idle: 1` khi không ai thao tác, để máy chủ không gia hạn phiên. */
export function markIdle(headers: Headers) {
  if (users > 0 && Date.now() - lastActivity >= IDLE_AFTER_MS) headers.set("X-User-Idle", "1");
}
