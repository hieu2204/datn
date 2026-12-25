import assert from "node:assert/strict";
import { test } from "node:test";
import {
  addDays,
  diffDays,
  formatCountdown,
  formatDateLong,
  formatDuration,
  formatMoney,
  formatRecent,
  formatTime,
  initials,
  toDateStr,
  weekdayOf,
} from "./format.ts";

test("giờ và ngày luôn theo giờ Việt Nam", () => {
  assert.equal(formatTime("2026-12-15T02:00:00Z"), "09:00");
  assert.equal(formatDateLong("2026-12-15T09:00:00+07:00"), "Thứ Ba, 15/12/2026");
  // 17:30 UTC đã sang ngày hôm sau ở Việt Nam.
  assert.equal(toDateStr("2026-12-14T17:30:00Z"), "2026-12-15");
  assert.equal(formatTime("2026-12-14T17:00:00Z"), "00:00");
});

test("cộng ngày và thứ trong tuần", () => {
  assert.equal(addDays("2026-12-31", 1), "2027-01-01");
  assert.equal(addDays("2027-03-01", -1), "2027-02-28");
  assert.equal(weekdayOf("2026-12-20"), 7);
  assert.equal(weekdayOf("2026-12-14"), 1);
  assert.equal(diffDays("2026-12-14T23:59:00+07:00", "2026-12-15T00:01:00+07:00"), 1);
});

test("đếm ngược làm tròn lên và không âm", () => {
  assert.equal(formatCountdown(582_000), "09:42");
  assert.equal(formatCountdown(400), "00:01");
  assert.equal(formatCountdown(0), "00:00");
  assert.equal(formatCountdown(-5000), "00:00");
});

test("tiền, thời lượng, mốc gần đây, chữ cái đầu", () => {
  assert.equal(formatMoney(300_000), "300.000đ");
  assert.equal(formatDuration(45), "45 giây");
  assert.equal(formatDuration(121), "3 phút");
  const now = "2026-12-15T10:00:00+07:00";
  assert.equal(formatRecent("2026-12-15T09:12:00+07:00", now), "Hôm nay, 09:12");
  assert.equal(formatRecent("2026-12-10T09:12:00+07:00", now), "Thứ Năm, 10/12");
  assert.equal(formatRecent("2026-12-02T09:12:00+07:00", now), "02/12/2026");
  assert.equal(initials("Trần Thị Hoa"), "TH");
  assert.equal(initials("Nguyễn Văn An"), "AN");
});
