"use client";

import { useSyncExternalStore } from "react";
import { getServerSecond, subscribeServerClock } from "./server-clock";

export { getServerNow, syncServerClock, syncServerClockFrom } from "./server-clock";

/** Giờ máy chủ làm tròn giây, tự cập nhật mỗi giây. null khi chưa biết giờ máy chủ. */
export function useServerNow(): number | null {
  return useSyncExternalStore(subscribeServerClock, getServerSecond, () => null);
}
