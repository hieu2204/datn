import type { Page } from "@playwright/test";
import { API, bookingUrl, demoDay, demoReset, expect, finishBooking, ORIGIN, slot, test } from "./helpers";

test.beforeAll(demoReset);

async function say(page: Page, text: string) {
  await page.getByTestId("chat-input").fill(text);
  await page.getByTestId("chat-send").click();
  await answered(page);
}
/** Lượt đang chảy hiện nút Dừng; xong thì trả lại nút Gửi. */
async function answered(page: Page) {
  await expect(page.getByTestId("chat-stop")).toBeHidden();
  await expect(page.getByTestId("chat-send")).toBeVisible();
}

const turns = (page: Page) => page.getByRole("list", { name: "Nội dung trò chuyện" });

for (const width of [1440, 375]) {
  test(`triệu chứng, hỏi an toàn, chọn khoa, giữ chỗ rồi Xác nhận (${width}px)`, async ({ open }) => {
    demoReset();
    const page = await open("acc-an", { viewport: { width, height: 812 }, hasTouch: width === 375 });
    await page.goto("/tro-ly");
    await expect(page.getByTestId("ai-mode-badge")).toHaveText("Chế độ cơ bản");
    await say(page, "Tôi hay đau ngực khi leo cầu thang, khoảng 1 tuần nay");
    await page.getByTestId("ai-triage-no").click();
    await answered(page);
    await page.getByTestId("ai-dept-tim-mach").last().click();
    await answered(page);
    await turns(page).getByTestId(/^slot-/).first().click();
    await answered(page);
    const card = page.getByTestId("ai-booking-card").last();
    await expect(card).toHaveAttribute("data-state", "active");
    // Chưa bấm Xác nhận thì chưa có lịch nào được tạo.
    const before = await (await page.request.get(`${API}/appointments`)).json();
    await card.getByTestId("confirm-booking").click();
    const code = (await page.getByTestId("appointment-code").last().innerText()).trim();
    const after = await (await page.request.get(`${API}/appointments`)).json();
    expect(after.counts.upcoming).toBe(before.counts.upcoming + 1);
    const booked = await (await page.request.get(`${API}/appointments/${code}`)).json();
    expect(booked.channel).toBe("ai_chat");
  });
}

test("đổi giờ rồi hủy lịch ngay trong trò chuyện, chỉ người dùng bấm", async ({ open }) => {
  demoReset();
  const page = await open("acc-an");
  const headers = { Origin: ORIGIN };
  // Lấy giờ trống đầu tiên từ ngày kia trở đi, để còn xa hạn đổi và hủy trước giờ khám.
  const { days } = await (await page.request.get(`${API}/doctors/le-minh/slots`)).json();
  const free: string = days.slice(2).flatMap((day: { slots: { status: string; starts_at: string }[] }) => day.slots).find((item: { status: string }) => item.status === "available").starts_at;
  const hold = await (await page.request.post(`${API}/holds`, { headers, data: { doctor_id: "le-minh", starts_at: free } })).json();
  const patients = await (await page.request.get(`${API}/patients`)).json();
  const booked = await (
    await page.request.post(`${API}/appointments`, {
      headers,
      data: { hold_id: hold.hold_id, patient_id: patients.items[0].id, reason: null, use_bhyt: false, remind_email: false, policy_accepted: true, conversation_id: null },
    })
  ).json();
  expect(booked.can_cancel).toBe(true);
  const current = async () => (await page.request.get(`${API}/appointments/${booked.code}`)).json();

  await page.goto("/tro-ly");
  await say(page, "Tôi muốn đổi lịch khám");
  // Trợ lý không tự đổi hay hủy gì.
  expect((await current()).status).toBe("confirmed");
  const card = turns(page).getByRole("article").filter({ hasText: booked.code });

  await card.getByTestId("ai-appointment-reschedule").click();
  const dialog = page.getByRole("dialog", { name: "Đổi giờ khám" });
  await dialog.getByTestId(/^slot-/).and(dialog.locator(":enabled")).first().click();
  await expect(dialog.getByTestId("hold-countdown")).toBeVisible();
  await dialog.getByTestId("confirm-reschedule").click();
  await expect(dialog).toBeHidden();
  await expect(card).toContainText("Đã đổi lịch 1/");
  expect((await current()).starts_at).not.toBe(booked.starts_at);

  await card.getByRole("button", { name: "Hủy lịch" }).click();
  await page.getByRole("dialog", { name: "Hủy lịch hẹn này?" }).getByRole("button", { name: "Hủy lịch" }).click();
  await expect(card).toContainText("Đã hủy");
  await expect(card.getByRole("button", { name: "Hủy lịch" })).toBeHidden();
  expect((await current()).status).toBe("cancelled");
});

test("cấp cứu: có nút gọi 115 và 113, bỏ mọi thẻ đặt, khóa đặt lịch ở cả giao diện lẫn máy chủ", async ({ open }) => {
  demoReset();
  const page = await open("acc-an");
  await page.goto("/tro-ly");
  await say(page, "Tôi hay ợ chua sau khi ăn, nên khám khoa nào?");
  await page.getByTestId(/^ai-dept-/).first().click();
  await answered(page);
  await say(page, "Bố tôi đau ngực dữ dội, vã mồ hôi, khó thở");
  const alert = page.getByTestId("ai-emergency").last();
  await expect(alert).toBeVisible();
  for (const number of ["115", "113"]) await expect(alert.getByRole("link", { name: `Gọi ${number}`, exact: true })).toHaveAttribute("href", `tel:${number}`);
  await expect(page.getByTestId("chat-locked")).toBeVisible();
  const chips = await turns(page).getByTestId(/^(slot|ai-dept)-/).all();
  expect(chips.length).toBeGreaterThan(0);
  for (const chip of chips) await expect(chip).toBeDisabled();

  // Vượt giao diện: giữ chỗ bằng biểu mẫu rồi xác nhận với hội thoại đang khóa phải bị từ chối.
  const conversation = new URL(page.url()).searchParams.get("c");
  const headers = { Origin: ORIGIN };
  const day = await demoDay(page);
  const hold = await (await page.request.post(`${API}/holds`, { headers, data: { doctor_id: "le-minh", starts_at: `${day}T09:00:00+07:00` } })).json();
  const patients = await (await page.request.get(`${API}/patients`)).json();
  const refused = await page.request.post(`${API}/appointments`, {
    headers,
    data: { hold_id: hold.hold_id, patient_id: patients.items[0].id, reason: null, use_bhyt: false, remind_email: false, policy_accepted: true, conversation_id: conversation },
  });
  expect(refused.status()).toBe(409);
  expect((await refused.json()).code).toBe("CONVERSATION_LOCKED");

  // Tải lại trang vẫn khóa.
  await page.reload();
  await expect(page.getByTestId("chat-locked")).toBeVisible();
});

test("đang có thẻ đặt lịch mà chuyển đỏ: thẻ biến mất, giờ được nhả, trang đặt lịch không còn giữ chỗ", async ({ open }) => {
  demoReset();
  const page = await open("acc-an");
  const day = await demoDay(page);
  await page.goto("/tro-ly");
  await say(page, "Tôi hay ợ chua sau khi ăn, nên khám khoa nào?");
  await page.getByTestId(/^ai-dept-/).first().click();
  await answered(page);
  await turns(page).getByTestId(/^slot-/).first().click();
  await answered(page);
  const card = page.getByTestId("ai-booking-card");
  await expect(card).toHaveAttribute("data-state", "active");
  const { hold } = await (await page.request.get(`${API}/holds/current`)).json();
  expect(hold).not.toBeNull();

  // Câu hỏi an toàn chưa trả lời: nút Xác nhận khóa, gọi thẳng máy chủ cũng bị từ chối.
  await say(page, "Tôi hay đau ngực khi leo cầu thang");
  await expect(page.getByTestId("ai-triage-yes")).toBeEnabled();
  await expect(card.getByTestId("confirm-booking")).toBeDisabled();
  await expect(card).toContainText("trả lời câu hỏi an toàn");
  const patients = await (await page.request.get(`${API}/patients`)).json();
  const early = await page.request.post(`${API}/appointments`, {
    headers: { Origin: ORIGIN },
    data: {
      hold_id: hold.hold_id,
      patient_id: patients.items[0].id,
      reason: null,
      use_bhyt: false,
      remind_email: false,
      policy_accepted: true,
      conversation_id: new URL(page.url()).searchParams.get("c"),
    },
  });
  expect(early.status()).toBe(400);

  await page.getByTestId("ai-triage-yes").click();
  await answered(page);
  await expect(page.getByTestId("ai-emergency")).toBeVisible();
  await expect(card).toHaveCount(0);
  await expect(page.getByTestId("hold-countdown")).toHaveCount(0);
  expect((await (await page.request.get(`${API}/holds/current`)).json()).hold).toBeNull();

  // Đi bằng liên kết trong trang để giữ nguyên bộ nhớ đệm: thanh giữ chỗ cũ không được hiện lại.
  await page.getByRole("link", { name: "Đặt lịch khám" }).first().click();
  await expect(page).toHaveURL(/\/dat-lich/);
  await page.waitForLoadState("networkidle");
  await expect(page.getByTestId("hold-countdown")).toHaveCount(0);
  await page.goto(`/dat-lich?buoc=3&bac-si=${hold.doctor.id}&ngay=${day}`);
  await expect(page.locator("main h1")).toBeVisible();
  await expect(page.getByTestId("hold-countdown")).toHaveCount(0);
  await page.goBack();
  await page.goBack();
  await expect(page.getByTestId("chat-locked")).toBeVisible();
  await expect(card).toHaveCount(0);
});

test("lịch sử và xóa: lặp 12 lần, cả hội thoại đang mở lẫn hội thoại khác", async ({ open }) => {
  demoReset();
  test.setTimeout(240_000);
  for (const width of [1440, 375]) {
    const page = await open("acc-an", { viewport: { width, height: 812 } });
    const openHistory = async () => {
      if (width === 375) await page.getByRole("button", { name: "Lịch sử trò chuyện" }).click();
    };
    const history = page.getByRole(width === 375 ? "dialog" : "complementary", { name: "Lịch sử trò chuyện" });
    const list = history.getByRole("navigation", { name: "Các cuộc trò chuyện" });
    await page.goto("/tro-ly");
    for (let round = 0; round < 6; round += 1) {
      await say(page, `Giờ làm việc của bệnh viện? lần ${width}-${round}a`);
      await openHistory();
      await history.getByTestId("chat-new").click();
      await expect(page.getByTestId("ai-answer")).toHaveCount(0);
      await say(page, `Khám BHYT cần mang gì? lần ${width}-${round}b`);
      // Xóa hội thoại khác rồi xóa chính hội thoại đang mở.
      for (const suffix of ["a", "b"]) {
        await openHistory();
        const link = list.getByRole("link").filter({ hasText: `${width}-${round}${suffix}` });
        await expect(link).toBeVisible();
        await link.hover();
        await list.locator("li").filter({ hasText: `${width}-${round}${suffix}` }).getByRole("button", { name: /Xóa cuộc trò chuyện/ }).click();
        await page.getByRole("dialog", { name: "Xóa cuộc trò chuyện?" }).getByRole("button", { name: "Xóa", exact: true }).click();
        await expect(page.getByRole("dialog", { name: "Xóa cuộc trò chuyện?" })).toBeHidden();
        await expect(link).toHaveCount(0);
        if (width === 375 && (await history.isVisible())) await page.keyboard.press("Escape");
        await expect(page.getByTestId("ai-answer")).toHaveCount(suffix === "a" ? 1 : 0);
      }
      await expect(page).toHaveURL(/\/tro-ly$/);
    }
    await page.reload();
    await openHistory();
    await expect(list.getByText("Chưa có cuộc trò chuyện nào.")).toBeVisible();
  }
});

test("mạng chậm: gửi tin ngay sau khi mở cuộc trò chuyện mới không làm mất câu trả lời", async ({ open }) => {
  demoReset();
  const page = await open("acc-an");
  await page.goto("/tro-ly");
  await say(page, "Giờ làm việc của bệnh viện?");
  await page.route(/\/tro-ly.*_rsc=/, async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 2_000));
    await route.continue();
  });
  for (const way of ["mới", "xóa"]) {
    const history = page.getByRole("complementary", { name: "Lịch sử trò chuyện" });
    if (way === "mới") await history.getByTestId("chat-new").click();
    else {
      await history.getByRole("link").first().hover();
      await history.getByRole("button", { name: /Xóa cuộc trò chuyện/ }).first().click();
      await page.getByRole("dialog").getByRole("button", { name: "Xóa", exact: true }).click();
    }
    await expect(page.getByTestId("ai-answer")).toHaveCount(0);
    await say(page, `Khám BHYT cần mang gì? ${way}`);
    await expect(page.getByTestId("ai-answer")).toHaveCount(1);
    // Lần chuyển trang chậm về tới sau câu trả lời.
    await page.waitForTimeout(3_500);
    await expect(page.getByTestId("ai-answer"), `sau khi ${way}`).toHaveCount(1);
    await expect(page).toHaveURL(/\?c=/);
  }
});

test("xóa hội thoại khi câu trả lời còn đang chảy", async ({ open }) => {
  demoReset();
  const page = await open("acc-an");
  await page.goto("/tro-ly");
  await say(page, "Giờ làm việc của bệnh viện?");
  // Giữ luồng mở: máy chủ đã nhận tin nhưng trình duyệt chưa thấy xong.
  await page.route("**/api/v1/chat/messages", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 3_000));
    await route.continue().catch(() => undefined);
  });
  await page.getByTestId("chat-input").fill("Khám BHYT cần mang gì?");
  await page.getByTestId("chat-send").click();
  const history = page.getByRole("complementary", { name: "Lịch sử trò chuyện" });
  await history.getByRole("link").first().hover();
  await history.getByRole("button", { name: /Xóa cuộc trò chuyện/ }).first().click();
  await page.getByRole("dialog").getByRole("button", { name: "Xóa", exact: true }).click();
  await expect(history.getByText("Chưa có cuộc trò chuyện nào.")).toBeVisible();
  await page.waitForTimeout(3_500);
  await expect(page.getByTestId("ai-answer")).toHaveCount(0);
  await expect(page).toHaveURL(/\/tro-ly$/);
  await expect(page.getByTestId("chat-send")).toBeVisible();
});

test("admin sửa tri thức thì câu trả lời đổi ngay", async ({ open }) => {
  demoReset();
  const admin = await open("acc-admin");
  await admin.goto("/quan-tri/tri-thuc");
  await admin.getByRole("button", { name: "Thêm tài liệu" }).first().click();
  const drawer = admin.getByRole("dialog", { name: "Thêm tài liệu" });
  await drawer.getByLabel("Tên tài liệu").fill("Bãi gửi xe đạp điện");
  await drawer.getByLabel("Nội dung (Markdown)").fill("## Bãi gửi xe đạp điện\n\nBãi gửi xe đạp điện nằm ở cổng số 7, mở từ 05:30.");
  await drawer.getByRole("button", { name: "Thêm tài liệu" }).click();
  await expect(admin.getByText("Đã thêm tài liệu")).toBeVisible();
  const guest = await open(null);
  await guest.goto("/tro-ly");
  await say(guest, "Bãi gửi xe đạp điện ở đâu?");
  await expect(guest.getByTestId("ai-answer").last()).toContainText("cổng số 7");

  await admin.getByRole("dialog").getByRole("tab", { name: "Sửa" }).click();
  await admin.getByRole("dialog").getByLabel("Nội dung (Markdown)").fill("## Bãi gửi xe đạp điện\n\nBãi gửi xe đạp điện nằm ở cổng số 9, mở từ 05:30.");
  await admin.getByRole("dialog").getByRole("button", { name: "Lưu tài liệu" }).click();
  await expect(admin.getByText("Đã lưu tài liệu")).toBeVisible();
  await say(guest, "Bãi gửi xe đạp điện ở đâu vậy?");
  await expect(guest.getByTestId("ai-answer").last()).toContainText("cổng số 9");
});

test("trợ lý hỏng hẳn thì vẫn đặt được bằng biểu mẫu", async ({ open }) => {
  demoReset();
  const page = await open("acc-an", { expectHttp: [404] });
  await page.route("**/api/v1/chat/**", (route) => route.fulfill({ status: 404, json: { code: "NOT_FOUND", message: "tắt", details: {} } }));
  await page.route("**/api/v1/triage/**", (route) => route.fulfill({ status: 404, json: { code: "NOT_FOUND", message: "tắt", details: {} } }));
  const day = await demoDay(page);
  await page.goto(bookingUrl("le-minh", day));
  await slot(page, "09:00").click();
  await page.getByTestId("to-step-3").click();
  expect(await finishBooking(page)).toMatch(/^BK-/);
});
