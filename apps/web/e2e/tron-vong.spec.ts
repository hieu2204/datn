import { API, bookingUrl, demoDay, demoReset, emailOf, expect, finishBooking, ORIGIN, PASSWORD, readMail, slot, test, type Who } from "./helpers";

test.beforeEach(demoReset);

test("trọn vòng: đặt, check-in, khám, đánh giá, duyệt, điểm bác sĩ đổi", async ({ open }) => {
  test.setTimeout(150_000);
  const patient = await open("acc-an");
  const day = await demoDay(patient);
  const doctorNow = async () => (await patient.request.get(`${API}/doctors/le-minh`)).json();
  const before = await doctorNow();

  await patient.goto(bookingUrl("le-minh", day));
  await slot(patient, "09:00").click();
  await patient.getByTestId("to-step-3").click();
  const code = await finishBooking(patient, "Đau ngực khi leo cầu thang");

  const desk = await open("acc-letan");
  await desk.goto("/le-tan/check-in");
  await desk.getByTestId("checkin-input").fill(code);
  await desk.getByTestId("checkin-submit").click();
  await expect(desk.getByTestId("checkin-result")).toContainText("Nguyễn Văn An");
  await expect(desk.getByText("Đau ngực khi leo cầu thang")).toHaveCount(0);

  const doctor = await open("acc-bs-minh");
  await doctor.goto("/bs");
  await doctor.getByRole("button", { name: /Nguyễn Văn An/ }).first().click();
  const panel = doctor.getByRole("region", { name: "Chi tiết ca khám" });
  await expect(panel).toContainText("Đau ngực khi leo cầu thang");
  await panel.getByTestId("action-start").click();
  await panel.getByTestId("doctor-note").fill("Điện tim bình thường.\nTái khám sau 1 tháng.");
  await panel.getByRole("button", { name: "Lưu ghi chú" }).click();
  await expect(doctor.getByText("Đã lưu ghi chú")).toBeVisible();
  await panel.getByTestId("action-complete").click();
  await doctor.getByRole("dialog").getByRole("button", { name: "Hoàn thành" }).click();
  await expect(panel).toContainText("Đã khám");

  await patient.goto(`/tai-khoan/lich-hen/${code}/danh-gia`);
  await expect(patient.getByTestId("review-submit")).toBeVisible();
  for (const group of await patient.getByRole("group").all()) await group.locator("label").nth(1).click();
  const comment = `Nhận xét tự động ${code}`;
  await patient.getByLabel("Nhận xét").fill(comment);
  await patient.getByTestId("review-submit").click();
  await expect(patient.getByText("Cảm ơn bạn đã đánh giá")).toBeVisible();
  expect((await doctorNow()).review_count, "chưa duyệt thì chưa tính").toBe(before.review_count);

  const admin = await open("acc-admin");
  await admin.goto("/quan-tri/danh-gia");
  await admin.locator("article").filter({ hasText: comment }).getByTestId("review-approve").click();
  await expect(admin.getByText("Đã duyệt, đánh giá hiện trên hồ sơ bác sĩ")).toBeVisible();

  const after = await doctorNow();
  expect(after.review_count).toBe(before.review_count + 1);
  expect(after.rating_distribution["2"]).toBe(before.rating_distribution["2"] + 1);
  await patient.goto("/bac-si/le-minh/danh-gia");
  await expect(patient.getByText(comment)).toBeVisible();
});

test("đăng ký, lấy mã OTP trong hộp thư giả, sai mã bị báo, đúng mã thì vào", async ({ open }) => {
  const page = await open(null, { expectHttp: [400] });
  const email = "e2e.moi@antam.example";
  await page.goto("/dang-ky");
  await page.getByLabel("Họ và tên").fill("Đỗ Thử Nghiệm");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Số điện thoại").fill("0912345678");
  await page.getByRole("textbox", { name: "Mật khẩu" }).fill(PASSWORD);
  await page.getByRole("button", { name: "Đăng ký" }).click();
  await expect(page.getByText("Bạn cần đồng ý để tạo tài khoản")).toBeVisible();
  await page.getByTestId("consent-terms").click();
  await page.getByRole("button", { name: "Đăng ký" }).click();
  await expect(page.getByText("Bạn cần đồng ý cho xử lý dữ liệu sức khỏe")).toBeVisible();
  await page.getByTestId("consent-health").click();
  await page.getByRole("button", { name: "Đăng ký" }).click();
  await expect(page).toHaveURL(/xac-thuc-otp/);
  expect(page.url()).not.toContain("antam.example");

  const mailbox = await page.context().newPage();
  const mail = await readMail(mailbox, email, /mã|OTP/i);
  const code = /\b\d{6}\b/.exec(mail)?.[0];
  expect(code).toBeDefined();
  const input = page.getByLabel("Mã xác thực").first();
  await input.click();
  await page.keyboard.type(code === "000000" ? "111111" : "000000");
  await expect(page.getByRole("alert").first()).toBeVisible();
  await input.click();
  await page.keyboard.type(code!);
  await expect(page).toHaveURL(/tai-khoan/);
  await expect(page.getByText("Đỗ Thử Nghiệm").first()).toBeVisible();
});

test("bệnh nhân và nhân viên đăng nhập ở hai trang riêng", async ({ open }) => {
  const page = await open(null, { expectHttp: [401] });
  const signIn = async (who: Who) => {
    await page.getByLabel("Email").fill(emailOf(who));
    await page.getByLabel("Mật khẩu", { exact: true }).fill(PASSWORD);
    await page.getByRole("button", { name: "Đăng nhập", exact: true }).click();
  };
  const refused = page.getByText("Email hoặc mật khẩu không đúng.");

  await page.goto("/dang-nhap");
  await expect(page.locator("main")).not.toContainText(/nhân viên/i);
  await signIn("acc-admin");
  await expect(refused).toBeVisible();

  await page.goto("/quan-tri/log-ai");
  await expect(page).toHaveURL(/\/nhan-vien\/dang-nhap\?next=/);
  await expect(page.getByTestId("google-login")).toHaveCount(0);
  await signIn("acc-an");
  await expect(refused).toBeVisible();
  await signIn("acc-admin");
  await expect(page).toHaveURL(`${ORIGIN}/quan-tri/log-ai`);
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await expect(page).toHaveURL(`${ORIGIN}/nhan-vien/dang-nhap`);
});

test("sai quyền: trang và API đều chặn", async ({ open }) => {
  const guest = await open(null, { expectHttp: [401] });
  for (const target of ["/tai-khoan", "/le-tan", "/bs", "/quan-tri"]) {
    await guest.goto(target);
    const login = target === "/tai-khoan" ? "/dang-nhap" : "/nhan-vien/dang-nhap";
    await expect(guest).toHaveURL(`${ORIGIN}${login}?next=${encodeURIComponent(target)}`);
  }
  const cases = [
    { who: "acc-an", pages: ["/le-tan", "/bs", "/quan-tri", "/quan-tri/cai-dat"], apis: ["/staff/appointments", "/admin/settings", "/admin/ai-logs"] },
    { who: "acc-letan", pages: ["/quan-tri", "/bs"], apis: ["/admin/overview", "/appointments", "/staff/my-week"] },
    { who: "acc-bs-lan", pages: ["/quan-tri", "/le-tan"], apis: ["/admin/settings", "/staff/queue"] },
    { who: "acc-admin", pages: ["/le-tan", "/bs"], apis: ["/staff/appointments", "/appointments"] },
  ] as const;
  for (const { who, pages, apis } of cases) {
    const page = await open(who, { expectHttp: [403, 404] });
    for (const target of pages) {
      await page.goto(target);
      await expect(page.getByText(/Trang này dành cho/), `${who} ${target}`).toBeVisible();
    }
    for (const api of apis) expect((await page.request.get(API + api)).status(), `${who} ${api}`).toBe(403);
  }
  // Lịch của người khác: không tồn tại, cả với bác sĩ khác.
  const owner = await open("acc-du");
  const { items } = await (await owner.request.get(`${API}/appointments`)).json();
  const code: string = items[0].code;
  const other = await open("acc-an", { expectHttp: [404] });
  expect((await other.request.get(`${API}/appointments/${code}`)).status()).toBe(404);
  await other.goto(`/tai-khoan/lich-hen/${code}`);
  await expect(other.getByText(code)).toHaveCount(0);
  const doctor = await open("acc-bs-lan");
  const minh = await open("acc-bs-minh");
  const day = await demoDay(minh);
  const list = await (await minh.request.get(`${API}/staff/appointments?date=${day}`)).json();
  expect((await doctor.request.get(`${API}/staff/appointments/${list.items[0].code}`)).status()).toBe(404);
});
