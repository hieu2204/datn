import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";
import { bookingUrl, demoDay, demoReset, expect, fillLogin, finishBooking, slot, test } from "./helpers";

/** Các trạng thái chỉ hiện sau khi bấm: hộp thoại, ngăn kéo, thẻ trong chat, lỗi. */
test.use({ trace: "off" });
test.beforeEach(demoReset);

async function inspect(page: Page, name: string, bad: string[]) {
  for (const width of [360, 1440]) {
    await page.setViewportSize({ width, height: 812 });
    // Chờ hoạt ảnh mở hộp thoại xong, nếu không axe đo màu lúc đang mờ.
    await page.waitForTimeout(400);
    const { violations } = await new AxeBuilder({ page }).analyze();
    for (const { id, impact, nodes } of violations) {
      if (impact === "serious" || impact === "critical") bad.push(`${name} ${width}px ${id}: ${nodes.slice(0, 3).map((node) => node.target.join(" ")).join(" | ")}`);
    }
    const extra = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    if (extra > 0) bad.push(`${name} ${width}px cuộn ngang ${extra}px`);
  }
}

for (const theme of ["light", "dark"] as const) {
  test(`axe ở trạng thái động, ${theme}`, async ({ open }) => {
    test.setTimeout(200_000);
    const bad: string[] = [];
    const setTheme = (page: Page) => page.addInitScript((value) => localStorage.setItem("antam-theme", value), theme);

    const guest = await open(null, { expectHttp: [401] });
    await setTheme(guest);
    const day = await demoDay(guest);
    await guest.goto(bookingUrl("le-minh", day));
    await slot(guest, "09:00").click();
    await expect(guest.getByTestId("login-dialog")).toBeVisible();
    await inspect(guest, "hộp đăng nhập", bad);
    await guest.goto("/dang-ky");
    await guest.getByRole("button", { name: "Đăng ký" }).click();
    await inspect(guest, "đăng ký báo lỗi", bad);
    await guest.goto("/bac-si");
    await guest.setViewportSize({ width: 360, height: 812 });
    await guest.getByRole("button", { name: /Bộ lọc|Lọc/ }).first().click();
    await inspect(guest, "ngăn lọc bác sĩ", bad);

    const page = await open("acc-an", { expectHttp: [409] });
    await setTheme(page);
    await page.goto(bookingUrl("le-minh", day));
    await slot(page, "09:00").click();
    await expect(page.getByTestId("hold-countdown").first()).toBeVisible();
    await inspect(page, "bước 2 đang giữ", bad);
    await page.goto("/tro-ly");
    const say = async (text: string) => {
      await page.getByTestId("chat-input").fill(text);
      await page.getByTestId("chat-send").click();
      await expect(page.getByTestId("chat-stop")).toBeHidden();
    };
    await say("Tôi hay đau ngực khi leo cầu thang");
    await inspect(page, "chat hỏi an toàn", bad);
    await page.getByTestId("ai-triage-no").click();
    await page.getByTestId("ai-dept-tim-mach").last().click();
    await page.getByTestId(/^slot-/).first().click();
    await expect(page.getByText(/đang giữ/i).first()).toBeVisible();
    await inspect(page, "chat hỏi đổi giờ đang giữ", bad);
    await say("Khám BHYT cần mang gì?");
    await inspect(page, "chat có nguồn", bad);
    await say("Tôi đau ngực dữ dội, khó thở, vã mồ hôi");
    await expect(page.getByTestId("ai-emergency")).toBeVisible();
    await inspect(page, "chat cấp cứu", bad);
    await page.goto("/tai-khoan/lich-hen");
    await page.getByRole("button", { name: "Hủy lịch" }).first().click();
    await inspect(page, "hộp hủy lịch", bad);
    await page.goto("/tai-khoan/ho-so");
    await page.getByRole("button", { name: /Thêm/ }).first().click();
    await inspect(page, "thêm người khám", bad);

    const admin = await open("acc-admin");
    await setTheme(admin);
    await admin.goto("/quan-tri/bac-si");
    await admin.getByTestId(/^sua-/).first().click();
    await inspect(admin, "sửa bác sĩ", bad);
    const desk = await open("acc-letan");
    await setTheme(desk);
    await desk.goto("/le-tan/check-in");
    await desk.getByTestId("checkin-input").fill("Khang");
    await desk.getByTestId("checkin-submit").click();
    await inspect(desk, "tìm để check-in", bad);
    await desk.goto("/le-tan");
    await desk.getByRole("row").getByTestId("action-reschedule").first().click();
    await expect(desk.getByTestId("reschedule-dialog").getByTestId(/^slot-/).first()).toBeVisible();
    await inspect(desk, "hộp đổi giờ hộ", bad);
    expect(bad).toEqual([]);
  });
}

test("bấm Xác nhận hai lần, rồi bấm Quay lại: vẫn đúng một lịch", async ({ open }) => {
  const page = await open("acc-an");
  const day = await demoDay(page);
  await page.goto(bookingUrl("le-minh", day));
  await slot(page, "09:00").click();
  await page.getByTestId("to-step-3").click();
  await page.getByTestId("to-step-4").click();
  await page.getByTestId("confirm-booking").dblclick();
  await expect(page.getByTestId("appointment-code")).toHaveText(/^BK-/);
  await page.goBack();
  await page.waitForTimeout(1_000);
  const { counts } = await (await page.request.get("/api/v1/appointments")).json();
  expect(counts.upcoming).toBe(2);
});

test("hết phiên giữa bước 4: đăng nhập lại tại chỗ rồi xác nhận được", async ({ open }) => {
  const page = await open("acc-an", { expectHttp: [401] });
  const day = await demoDay(page);
  await page.goto(bookingUrl("le-minh", day));
  await slot(page, "09:00").click();
  await page.getByTestId("to-step-3").click();
  await page.getByTestId("booking-reason").fill("Hồi hộp");
  await page.getByTestId("to-step-4").click();
  await page.context().clearCookies();
  await page.getByTestId("confirm-booking").click();
  await expect(page.getByTestId("login-dialog")).toBeVisible();
  await fillLogin(page, "acc-an");
  await expect(page.getByText("Hồi hộp")).toBeVisible();
  await page.getByTestId("confirm-booking").click();
  await expect(page.getByTestId("appointment-code")).toHaveText(/^BK-/);
});

test("nội dung có thẻ HTML hiện nguyên chữ ở bác sĩ và trong thư", async ({ open }) => {
  const page = await open("acc-an");
  const day = await demoDay(page);
  await page.goto(bookingUrl("le-minh", day));
  await slot(page, "09:00").click();
  await page.getByTestId("to-step-3").click();
  const evil = '<img src=x onerror="document.title=1"> & <b>đau</b>';
  await finishBooking(page, evil);
  const doctor = await open("acc-bs-minh");
  await doctor.goto("/bs");
  await doctor.getByRole("button", { name: /Nguyễn Văn An/ }).first().click();
  await expect(doctor.getByRole("region", { name: "Chi tiết ca khám" })).toContainText(evil);
});
