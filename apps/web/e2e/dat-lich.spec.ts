import { bookingUrl, demoDay, demoReset, emailOf, expect, fillLogin, finishBooking, readMail, slot, test } from "./helpers";

test.beforeEach(demoReset);

for (const width of [1440, 375]) {
  test(`khách tìm bác sĩ, chọn giờ, đăng nhập giữa chừng, đặt lịch và nhận thư (${width}px)`, async ({ open }) => {
    const page = await open(null, { viewport: { width, height: 812 }, hasTouch: width === 375, expectHttp: [401] });
    await page.goto("/bac-si");
    await page.getByLabel("Tìm theo tên bác sĩ").fill("le minh");
    await expect(page).toHaveURL(/le(\+|%20)minh/);
    await page.locator("article").filter({ hasText: "Lê Minh" }).getByRole("link", { name: "Xem hồ sơ" }).click();
    await expect(page.getByRole("heading", { level: 1, name: /Lê Minh/ })).toBeVisible();
    await slot(page, "09:00").click();
    await page.getByRole("link", { name: "Tiếp tục đặt lịch" }).click();

    await expect(slot(page, "09:00")).toHaveAttribute("aria-pressed", "true");
    await page.getByTestId("to-step-3").click();
    await fillLogin(page, "acc-an");
    await expect(page.getByTestId("hold-countdown").first()).toBeVisible();
    const code = await finishBooking(page, "Đau ngực khi leo cầu thang");
    // Số thứ tự 0042 là hợp đồng dữ liệu demo.
    expect(code).toMatch(/^BK-\d{8}-0042$/);

    const mail = await readMail(page, emailOf("acc-an"), /xác nhận|đặt lịch/i);
    expect(mail).toContain(code);
    expect(mail).toContain("09:00");
  });
}

test("hai trình duyệt cùng bấm 09:00: đúng một người được, người kia nhận giờ gợi ý", async ({ open }) => {
  const pages = [await open("acc-an", { expectHttp: [409] }), await open("acc-binh", { expectHttp: [409] })];
  const day = await demoDay(pages[0]!);
  for (const page of pages) {
    await page.goto(bookingUrl("le-minh", day));
    await expect(slot(page, "09:00")).toBeEnabled();
  }
  await Promise.all(pages.map((page) => slot(page, "09:00").click()));
  const won = await Promise.all(
    pages.map(async (page) => {
      const held = page.getByTestId("hold-countdown").first();
      const taken = page.getByTestId("error-SLOT_TAKEN");
      await expect(held.or(taken).first()).toBeVisible();
      return !(await taken.isVisible());
    }),
  );
  expect(won.filter(Boolean)).toHaveLength(1);

  const loser = pages[won.indexOf(false)]!;
  await loser.getByTestId("error-SLOT_TAKEN").getByTestId(/^slot-/).first().click();
  await expect(loser.getByTestId("hold-countdown").first()).toBeVisible();
  for (const page of pages) await page.getByTestId("to-step-3").click();
  const codes = [await finishBooking(pages[0]!), await finishBooking(pages[1]!)];
  expect(new Set(codes).size).toBe(2);
});

test("đổi lịch giữ nguyên mã, hết lượt đổi thì chặn, hủy thì trả giờ", async ({ open }) => {
  const page = await open("acc-an");
  await page.goto("/tai-khoan/lich-hen");
  // Lịch mẫu của An: bé Khang, 08:30 với BS Nguyễn Lan, đã đổi 1/2 lần.
  const code = (await page.getByTestId("appointment-code").first().innerText()).trim();
  const old = await (await page.request.get(`/api/v1/appointments/${code}`)).json();
  await page.goto(`/tai-khoan/lich-hen/${code}/doi-lich`);
  // Đổi trong cùng ngày: dời về hôm nay thì theo luật 4 giờ sẽ không hủy được nữa.
  const sameDay = page.getByTestId(`day-${old.starts_at.slice(0, 10)}`);
  await expect(page.locator('[data-testid^="slot-"]').first()).toBeVisible();
  if (!(await sameDay.isVisible())) await page.getByRole("button", { name: "Các ngày sau" }).click();
  await sameDay.click();
  await expect(sameDay).toHaveAttribute("aria-pressed", "true");
  const target = page.locator('[data-testid^="slot-"][data-status="available"]').first();
  const time = (await target.innerText()).trim();
  await target.click();
  await page.getByTestId("confirm-reschedule").click();
  await expect(page).toHaveURL(new RegExp(`/tai-khoan/lich-hen/${code}$`));
  await expect(page.getByText(time).first()).toBeVisible();
  await expect(page.getByText(code).first()).toBeVisible();

  await page.goto(`/tai-khoan/lich-hen/${code}/doi-lich`);
  await expect(page.getByTestId("reschedule-blocked")).toBeVisible();

  await page.goto(`/tai-khoan/lich-hen/${code}`);
  await page.getByRole("button", { name: "Hủy lịch" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Hủy lịch" }).click();
  await expect(page.getByRole("dialog")).toBeHidden();
  await expect(page.getByText("Đã hủy", { exact: true }).first()).toBeVisible();

  const { items } = await (await page.request.get("/api/v1/appointments?tab=cancelled")).json();
  const starts: string = items.find((item: { code: string }) => item.code === code).starts_at;
  const { days } = await (await page.request.get(`/api/v1/doctors/nguyen-lan/slots?from=${starts.slice(0, 10)}&to=${starts.slice(0, 10)}`)).json();
  expect(days[0].slots.find((item: { starts_at: string }) => item.starts_at === starts).status).toBe("available");
});

test("admin đổi thời gian giữ chỗ có tác dụng ngay; hết giờ thì người khác lấy được", async ({ open }) => {
  test.setTimeout(180_000);
  const admin = await open("acc-admin");
  await admin.goto("/quan-tri/cai-dat");
  await admin.getByTestId("setting-hold-minutes").fill("1");
  await admin.getByTestId("settings-save").click();
  await expect(admin.getByTestId("settings-save")).toBeDisabled();
  await expect(admin.getByTestId("setting-hold-minutes")).toHaveValue("1");

  const an = await open("acc-an", { expectHttp: [409] });
  const day = await demoDay(an);
  await an.goto(bookingUrl("le-minh", day));
  await slot(an, "09:00").click();
  await expect(an.getByTestId("hold-countdown").first()).toContainText(/00:5\d|01:00|0:5\d|1:00/);
  await an.getByTestId("to-step-3").click();
  await an.getByTestId("booking-reason").fill("Hồi hộp");
  const expired = an.getByTestId("hold-expired");
  await expect(expired).toBeVisible({ timeout: 75_000 });

  const binh = await open("acc-binh");
  await binh.goto(bookingUrl("le-minh", day));
  await slot(binh, "09:00").click();
  await expect(binh.getByTestId("hold-countdown").first()).toBeVisible();

  await expired.getByRole("button", { name: /Giữ lại giờ/ }).click();
  await expect(expired.getByRole("alert")).toBeVisible();
  await expired.getByRole("button", { name: "Chọn giờ khác" }).click();
  await expect(slot(an, "09:00")).toBeDisabled();
  await slot(an, "09:15").click();
  await an.getByTestId("to-step-3").click();
  // Thông tin đã nhập không mất khi hết giờ.
  await expect(an.getByTestId("booking-reason")).toHaveValue("Hồi hộp");
});

test("đặt lịch trọn luồng chỉ bằng bàn phím", async ({ open }) => {
  const page = await open("acc-an");
  await page.goto("/dat-lich");
  const focusedId = () => page.evaluate(() => document.activeElement?.getAttribute("data-testid") ?? "");
  /** Bấm Tab tới khi tiêu điểm vào đúng nút; quá số lần thì coi như không tới được. */
  const tabTo = async (id: RegExp, limit = 90) => {
    for (let press = 0; press < limit; press += 1) {
      if (id.test(await focusedId())) return;
      await page.keyboard.press("Tab");
    }
    throw new Error(`Tab ${limit} lần không tới ${id}`);
  };
  await expect(page.getByTestId("dept-tim-mach")).toBeVisible();
  await tabTo(/^dept-tim-mach$/);
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("doctor-le-minh")).toBeVisible();
  // Nhóm radio là một điểm dừng Tab, đi trong nhóm bằng mũi tên.
  await tabTo(/^doctor-/);
  for (let press = 0; press < 12 && (await focusedId()) !== "doctor-le-minh"; press += 1) await page.keyboard.press("ArrowDown");
  expect(await focusedId()).toBe("doctor-le-minh");
  await page.keyboard.press("Space");
  await tabTo(/^to-step-2$/);
  await page.keyboard.press("Enter");
  await expect(slot(page, "09:00")).toBeEnabled();
  await tabTo(/^slot-0900$/);
  // Tiêu điểm phải nhìn thấy được.
  expect(await page.evaluate(() => getComputedStyle(document.activeElement!).outlineStyle)).not.toBe("none");
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("hold-countdown").first()).toBeVisible();
  await tabTo(/^to-step-3$/);
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("booking-reason")).toBeVisible();
  await tabTo(/^booking-reason$/);
  await page.keyboard.type("Hoi hop");
  await tabTo(/^to-step-4$/);
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("accept-policy")).toBeVisible();
  await tabTo(/^accept-policy$/);
  await page.keyboard.press("Space");
  await tabTo(/^confirm-booking$/);
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("appointment-code")).toHaveText(/^BK-/);
});

test("tài khoản bị khóa và tài khoản đủ 3 lịch được báo rõ lý do", async ({ open }) => {
  const locked = await open("acc-khoa", { expectHttp: [403] });
  const day = await demoDay(locked);
  await locked.goto(bookingUrl("le-minh", day));
  await expect(locked.getByTestId("error-ACCOUNT_LOCKED")).toBeVisible();
  const full = await open("acc-du", { expectHttp: [409] });
  await full.goto(bookingUrl("le-minh", day));
  await slot(full, "09:00").click();
  await expect(full.getByTestId("error-LIMIT_UPCOMING")).toBeVisible();
});
