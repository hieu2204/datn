import type { Page } from "@playwright/test";
import { bookingUrl, demoDay, demoReset, expect, finishBooking, ORIGIN, slot, test } from "./helpers";

test.beforeEach(demoReset);

async function book(page: Page, day: string, time: string): Promise<string> {
  await page.goto(bookingUrl("le-minh", day));
  await slot(page, time).click();
  await page.getByTestId("to-step-3").click();
  return finishBooking(page);
}

const freeSlot = '[data-testid^="slot-"][data-status="available"]';

test("bác sĩ nghỉ: người bệnh tự đổi giờ, lễ tân gọi và đổi hộ người còn lại", async ({ open }) => {
  test.setTimeout(180_000);
  const an = await open("acc-an");
  const binh = await open("acc-binh");
  const day = await demoDay(an);
  const codeAn = await book(an, day, "09:00");
  const codeBinh = await book(binh, day, "09:15");

  const admin = await open("acc-admin", { expectHttp: [409] });
  await admin.goto("/quan-tri/bac-si");
  await admin.getByLabel("Tìm bác sĩ").fill("le minh");
  await admin.getByRole("button", { name: "Tìm", exact: true }).click();
  await admin.getByTestId("sua-le-minh").click();
  await admin.getByRole("tab", { name: /Ngày nghỉ/ }).click();
  await admin.getByRole("button", { name: /Ngày nghỉ.*Chọn ngày/ }).click();
  await admin.locator(`[data-date="${day}"]`).click();
  await admin.getByRole("textbox", { name: /Lý do/ }).fill("Nghỉ ốm");
  const affected = admin.getByTestId("affected-appointments");
  await expect(affected.getByText(codeAn)).toBeVisible();
  await expect(affected.getByText(codeBinh)).toBeVisible();
  await admin.getByTestId("leave-save").click();
  await expect(admin.getByText(/đã vào danh sách Cần xử lý/)).toBeVisible();

  await an.goto(`/tai-khoan/lich-hen/${codeAn}`);
  await expect(an.getByTestId("appointment-affected")).toBeVisible();
  await an.getByTestId("affected-pick-time").click();
  await an.locator(freeSlot).first().click();
  await an.getByTestId("confirm-reschedule").click();
  await expect(an).toHaveURL(`${ORIGIN}/tai-khoan/lich-hen/${codeAn}`);
  await expect(an.getByTestId("appointment-affected")).toHaveCount(0);

  const desk = await open("acc-letan");
  await desk.goto("/le-tan");
  const menu = desk.getByRole("navigation", { name: "Menu lễ tân" }).getByRole("link", { name: /Cần xử lý/ });
  await expect(menu).toContainText(/\d+ việc đang chờ/);
  await menu.click();
  await expect(desk).toHaveURL(`${ORIGIN}/le-tan/can-xu-ly`);
  // Bản thẻ cho điện thoại cũng nằm trong DOM nên chỉ tìm trong bảng.
  const table = desk.getByRole("table", { name: "Lịch hẹn cần xử lý" });
  const row = table.getByRole("row").filter({ hasText: codeBinh });
  await expect(row).toContainText("Bác sĩ nghỉ");
  await expect(table.getByRole("row").filter({ hasText: codeAn })).toHaveCount(0);

  await expect(row.getByTestId("patient-phone")).toHaveCount(0);
  await row.getByTestId("reveal-phone").click();
  await expect(row.getByTestId("patient-phone")).toHaveAttribute("href", /^tel:0\d{9}$/);
  await expect(row).toContainText("đã ghi nhật ký");

  await row.getByTestId("action-reschedule").click();
  const dialog = desk.getByTestId("reschedule-dialog");
  await dialog.locator(freeSlot).first().click();
  await expect(dialog.getByTestId("reschedule-submit")).toBeDisabled();
  await dialog.getByLabel("Lý do đổi giờ").fill("Bác sĩ nghỉ ốm, đã gọi và người bệnh đồng ý");
  await dialog.getByTestId("reschedule-submit").click();
  await expect(dialog).toBeHidden();
  await expect(row).toHaveCount(0);

  const moved = await (await binh.request.get(`/api/v1/appointments/${codeBinh}`)).json();
  expect(moved.needs_action_reason).toBeNull();
  expect(moved.starts_at.slice(0, 10)).not.toBe(day);
  expect(moved.reschedule_count, "bệnh viện đổi thì không trừ lượt của người bệnh").toBe(0);

  await admin.goto("/quan-tri/nhat-ky");
  const log = admin.getByRole("table", { name: "Nhật ký thao tác" });
  await expect(log.getByText("Xem số điện thoại đầy đủ").first()).toBeVisible();
  await expect(log.getByText("Đổi giờ hộ").first()).toBeVisible();
});

test("sau check-in người bệnh thấy lượt; người bỏ về rời hàng đợi", async ({ open }) => {
  const an = await open("acc-an");
  const code = await book(an, await demoDay(an), "09:00");
  const desk = await open("acc-letan");
  await desk.goto("/le-tan/check-in");
  await desk.getByTestId("checkin-input").fill(code);
  await desk.getByTestId("checkin-submit").click();
  await expect(desk.getByTestId("checkin-result")).toBeVisible();

  await an.goto(`/tai-khoan/lich-hen/${code}`);
  await expect(an.getByTestId("visit-queue")).toContainText(/người trước bạn|Sắp tới lượt bạn/);

  await desk.goto("/le-tan/hang-doi");
  const waiting = desk.locator("article li").filter({ hasText: "Nguyễn Văn An" });
  await waiting.getByTestId("action-cancel").click();
  const dialog = desk.getByRole("dialog", { name: /bỏ về/ });
  await dialog.getByLabel("Lý do bỏ về").fill("Có việc gấp");
  await dialog.getByRole("button", { name: "Ghi nhận bỏ về" }).click();
  await expect(dialog).toBeHidden();
  await expect(waiting).toHaveCount(0);
});

test("ghi chú bác sĩ tự lưu, không mất khi chuyển trang hay khi lưu lỗi", async ({ open }) => {
  const an = await open("acc-an");
  const code = await book(an, await demoDay(an), "09:00");
  const desk = await open("acc-letan");
  const checkedIn = await desk.request.post("/api/v1/staff/check-in", { headers: { Origin: ORIGIN }, data: { code } });
  expect(checkedIn.status()).toBe(200);

  const doctor = await open("acc-bs-minh", { expectHttp: [429] });
  const menu = doctor.getByRole("navigation", { name: "Menu bác sĩ" });
  const note = doctor.getByTestId("doctor-note");
  const status = doctor.getByTestId("note-status");
  await doctor.goto("/bs");
  await doctor.getByRole("table").getByRole("button", { name: /Nguyễn Văn An/ }).first().click();
  await doctor.getByTestId("action-start").click();
  await note.fill("Huyết áp 130/80.");
  await expect(status).toContainText("Đã lưu nháp lúc");

  // Rời trang ngay khi vừa gõ, chưa kịp tự lưu.
  await note.fill("Huyết áp 130/80. Hẹn tái khám.");
  await menu.getByRole("link", { name: "Lịch tuần" }).click();
  await expect(doctor).toHaveURL(`${ORIGIN}/bs/tuan`);
  await menu.getByRole("link", { name: "Lịch khám hôm nay" }).click();
  await expect(note).toHaveValue("Huyết áp 130/80. Hẹn tái khám.");
  await expect(status).toContainText("Đã lưu nháp lúc");
  // Tải lại hẳn trang: chữ đọc từ máy chủ chứ không phải từ bộ nhớ.
  await doctor.reload();
  await expect(note).toHaveValue("Huyết áp 130/80. Hẹn tái khám.");

  const noteUrl = "**/api/v1/staff/appointments/*/note";
  await doctor.route(noteUrl, (route) => route.fulfill({ status: 429, json: { code: "RATE_LIMITED", message: "", details: {} } }));
  await note.fill("Bản sửa cuối");
  await expect(status).toContainText("Chưa lưu được");
  await menu.getByRole("link", { name: "Lịch tuần" }).click();
  const leave = doctor.getByTestId("note-leave-dialog");
  await expect(leave).toBeVisible();
  await expect(doctor).toHaveURL(`${ORIGIN}/bs`);
  await doctor.unroute(noteUrl);
  await leave.getByRole("button", { name: "Lưu lại rồi đi" }).click();
  await expect(doctor).toHaveURL(`${ORIGIN}/bs/tuan`);

  await menu.getByRole("link", { name: "Lịch khám hôm nay" }).click();
  await expect(note).toHaveValue("Bản sửa cuối");
  await doctor.getByTestId("action-complete").click();
  await doctor.getByRole("dialog").getByRole("button", { name: "Hoàn thành" }).click();
  // Xong ca thì khung chi tiết vẫn là người vừa khám.
  const panel = doctor.getByRole("region", { name: "Chi tiết ca khám" });
  await expect(panel).toContainText("Đã khám");
  await expect(panel).toContainText("Nguyễn Văn An");
  await expect(panel).toContainText("Bản sửa cuối");
});
