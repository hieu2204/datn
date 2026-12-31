import type { Page } from "@playwright/test";
import { API, bookingUrl, demoDay, demoReset, emailOf, expect, finishBooking, ORIGIN, readMail, slot, test } from "./helpers";

// Bộ ghi trace chèn mã vào trang nên phải tắt khi kiểm CSP.
test.use({ trace: "off" });
test.beforeEach(demoReset);

const headers = { Origin: ORIGIN };
/** Mã nào chạy được sẽ để lại dấu trong `window.__xss`. */
const evil = (where: string) => `<script>window.__xss="${where}"</script><img src=x onerror="window.__xss='${where}'">`;

async function clean(page: Page, where: string) {
  await page.waitForLoadState("networkidle");
  const found = await page.evaluate(() => ({
    ran: (window as unknown as { __xss?: string }).__xss ?? null,
    injected: document.querySelectorAll("img[onerror], [onclick], [onload], a[href^='javascript' i]").length,
  }));
  expect(found, where).toEqual({ ran: null, injected: 0 });
}

test("trang và API có đủ header bảo mật", async ({ open }) => {
  const page = await open(null);
  for (const target of ["/", "/dang-nhap", "/tro-ly", "/bac-si/le-minh", "/khong-co-trang-nay"]) {
    const sent = (await page.request.get(target)).headers();
    expect(sent["content-security-policy"], target).toContain("script-src-attr 'none'");
    expect(sent["content-security-policy"], target).toContain("frame-ancestors 'none'");
    expect(sent["content-security-policy"], target).not.toContain("unsafe-eval");
    expect(sent["x-content-type-options"], target).toBe("nosniff");
    expect(sent["x-frame-options"], target).toBe("DENY");
    expect(sent["referrer-policy"], target).toBe("strict-origin-when-cross-origin");
    // Camera chỉ mở cho chính trang này (lễ tân quét QR check-in); micro vẫn tắt hẳn.
    expect(sent["permissions-policy"], target).toContain("camera=(self), microphone=()");
    expect(sent["x-powered-by"], target).toBeUndefined();
  }
});

test("CSP chặn thật: onerror=, script ngoài, gửi dữ liệu ra ngoài", async ({ browser }) => {
  // Không dùng `open`: các lần bị chặn cố ý ghi lỗi console.
  const context = await browser.newContext();
  const page = await context.newPage();
  await page.goto("/");
  const result = await page.evaluate(async () => {
    const blocked: string[] = [];
    document.addEventListener("securitypolicyviolation", (event) => blocked.push(event.effectiveDirective));
    const box = document.createElement("div");
    box.innerHTML = `<img src="data:," onerror="window.__xss=1">`;
    document.body.append(box);
    const script = document.createElement("script");
    script.src = "https://example.invalid/x.js";
    document.body.append(script);
    const sent = await fetch("https://example.invalid/").then(() => true, () => false);
    await new Promise((resolve) => setTimeout(resolve, 500));
    return { ran: (window as unknown as { __xss?: number }).__xss ?? null, sent, blocked: [...new Set(blocked)].sort() };
  });
  expect(result).toEqual({ ran: null, sent: false, blocked: ["connect-src", "script-src-attr", "script-src-elem"] });
  await context.close();
});

test("tên người dùng, tên người khám, lý do khám chứa mã chỉ hiện thành chữ", async ({ open }) => {
  const page = await open("acc-an");
  const name = evil("ten").slice(0, 100);
  expect((await page.request.patch(`${API}/me`, { headers, data: { full_name: name } })).status()).toBe(200);
  const { items } = await (await page.request.get(`${API}/patients`)).json();
  const self = items.find((item: { relation: string }) => item.relation === "self");
  expect((await page.request.patch(`${API}/patients/${self.id}`, { headers, data: { full_name: name } })).status()).toBe(200);
  await page.goto("/tai-khoan/ho-so");
  await expect(page.locator("main").getByText("<script>window.__xss").first()).toBeVisible();
  await clean(page, "hồ sơ");
  await page.goto("/tro-ly");
  await clean(page, "lời chào trợ lý");
  await page.goto(bookingUrl("le-minh", await demoDay(page)));
  await slot(page, "09:00").click();
  await page.getByTestId("to-step-3").click();
  const code = await finishBooking(page, evil("ly-do"));
  await clean(page, "đặt xong");

  const desk = await open("acc-letan");
  await desk.goto("/le-tan/check-in");
  await desk.getByTestId("checkin-input").fill(code);
  await desk.getByTestId("checkin-submit").click();
  await expect(desk.getByTestId("checkin-result")).toContainText("<script>");
  await clean(desk, "lễ tân");
  const doctor = await open("acc-bs-minh");
  await doctor.goto("/bs");
  await doctor.getByRole("button", { name: /<script>/ }).first().click();
  await expect(doctor.getByRole("region", { name: "Chi tiết ca khám" })).toContainText("onerror=");
  await clean(doctor, "bác sĩ");

  const mail = await readMail(page, emailOf("acc-an"), /xác nhận|đặt lịch/i);
  expect(mail.text).toContain(code);
  // Chữ người dùng nhập phải được thoát trong thư HTML.
  expect(mail.html).not.toMatch(/<script|<img[^>]+onerror/i);
});

test("đánh giá chứa mã chỉ hiện thành chữ ở trang duyệt và trang công khai", async ({ open }) => {
  const page = await open("acc-an");
  await page.goto(bookingUrl("le-minh", await demoDay(page)));
  await slot(page, "09:00").click();
  await page.getByTestId("to-step-3").click();
  const code = await finishBooking(page);
  const desk = await open("acc-letan");
  const doctor = await open("acc-bs-minh");
  expect((await desk.request.post(`${API}/staff/check-in`, { headers, data: { code } })).status()).toBe(200);
  for (const action of ["start", "complete"]) {
    expect((await doctor.request.post(`${API}/staff/appointments/${code}/${action}`, { headers, data: { doctor_note: "Ổn" } })).status(), action).toBe(200);
  }
  await page.goto(`/tai-khoan/lich-hen/${code}/danh-gia`);
  await expect(page.getByTestId("review-submit")).toBeVisible();
  for (const group of await page.getByRole("group").all()) await group.locator("label").nth(4).click();
  await page.getByLabel("Nhận xét").fill(evil("danh-gia"));
  await page.getByTestId("review-submit").click();
  await expect(page.getByText("Cảm ơn bạn đã đánh giá")).toBeVisible();

  const admin = await open("acc-admin");
  await admin.goto("/quan-tri/danh-gia");
  const card = admin.locator("article").filter({ hasText: "danh-gia" });
  await expect(card).toContainText("<script>");
  await clean(admin, "duyệt đánh giá");
  await card.getByTestId("review-approve").click();
  await expect(admin.getByText("Đã duyệt, đánh giá hiện trên hồ sơ bác sĩ")).toBeVisible();
  await page.goto("/bac-si/le-minh/danh-gia");
  await expect(page.getByText("onerror=").first()).toBeVisible();
  await clean(page, "đánh giá công khai");
});

test("tài liệu tri thức chứa mã: xem trước, câu trả lời và nguồn đều an toàn", async ({ open }) => {
  const admin = await open("acc-admin");
  const title = `Bãi gửi xe đạp điện ${evil("tieu-de")}`;
  const body = `## Bãi gửi xe đạp điện\n\nBãi gửi xe đạp điện ở tầng thượng. ${evil("noi-dung")} [bấm đây](javascript:window.__xss=1)`;
  const made = await admin.request.post(`${API}/admin/kb`, {
    headers,
    data: { title, kind: "guide", status: "approved", ai_use: "cite", source_label: evil("nguon"), body_md: body },
  });
  expect(made.status(), await made.text()).toBe(201);
  await admin.goto("/quan-tri/tri-thuc");
  await admin.getByRole("button", { name: /Bãi gửi xe đạp điện/ }).first().click();
  await expect(admin.getByRole("dialog")).toContainText("tầng thượng");
  await clean(admin, "xem tài liệu");

  const guest = await open(null);
  await guest.goto("/tro-ly");
  const say = async (text: string) => {
    await guest.getByTestId("chat-input").fill(text);
    await guest.getByTestId("chat-send").click();
    await expect(guest.getByTestId("chat-stop")).toBeHidden();
  };
  await say("Bãi gửi xe đạp điện ở đâu?");
  await expect(guest.getByTestId("ai-answer").last()).toContainText("tầng thượng");
  await expect(guest.getByTestId("ai-sources").last()).toContainText("<script>");
  await say(evil("cau-hoi"));
  await expect(guest.getByRole("list", { name: "Nội dung trò chuyện" })).toContainText("cau-hoi");
  await clean(guest, "chat");
});
