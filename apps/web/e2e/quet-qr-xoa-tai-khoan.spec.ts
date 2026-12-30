import { API, demoDay, demoReset, expect, ORIGIN, PASSWORD, test } from "./helpers";

test.beforeAll(demoReset);

test("lễ tân quét mã QR bằng camera để check-in", async ({ open }) => {
  demoReset();
  const patient = await open("acc-an");
  const headers = { Origin: ORIGIN };
  const day = await demoDay(patient);
  const hold = await (await patient.request.post(`${API}/holds`, { headers, data: { doctor_id: "le-minh", starts_at: `${day}T09:00:00+07:00` } })).json();
  const patients = await (await patient.request.get(`${API}/patients`)).json();
  const booked = await (
    await patient.request.post(`${API}/appointments`, {
      headers,
      data: { hold_id: hold.hold_id, patient_id: patients.items[0].id, reason: null, use_bhyt: false, remind_email: false, policy_accepted: true, conversation_id: null },
    })
  ).json();
  await patient.goto(`/tai-khoan/lich-hen/${booked.code}`);
  // Lấy đúng hình QR người bệnh thấy, làm "hình camera" cho máy lễ tân.
  const qr = await patient.locator("svg").filter({ hasText: `Mã QR check-in của lịch ${booked.code}` }).first().evaluate((svg) => svg.outerHTML);

  const desk = await open("acc-letan");
  await desk.addInitScript((markup: string) => {
    navigator.mediaDevices.getUserMedia = async () => {
      const image = new Image();
      image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(markup.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg" color="black"'))}`;
      await image.decode();
      const canvas = document.createElement("canvas");
      canvas.width = canvas.height = 400;
      const context = canvas.getContext("2d")!;
      const draw = () => {
        context.fillStyle = "white";
        context.fillRect(0, 0, 400, 400);
        context.drawImage(image, 50, 50, 300, 300);
      };
      draw();
      setInterval(draw, 100);
      return canvas.captureStream(10);
    };
  }, qr);
  await desk.goto("/le-tan/check-in");
  await desk.getByTestId("open-camera").click();
  // Đọc được mã thì hộp tự đóng và lịch chuyển sang đã đến.
  await expect(desk.getByRole("dialog", { name: "Quét mã QR check-in" })).toBeHidden();
  await expect.poll(async () => (await (await patient.request.get(`${API}/appointments/${booked.code}`)).json()).status).toBe("checked_in");
});

test("người bệnh tự xóa tài khoản sau khi hủy hết lịch", async ({ open }) => {
  demoReset();
  const page = await open("acc-an", { expectHttp: [400, 401] });
  const headers = { Origin: ORIGIN };
  await page.goto("/tai-khoan/cai-dat");
  await page.getByTestId("delete-account").click();
  const dialog = page.getByRole("dialog", { name: "Xóa tài khoản vĩnh viễn?" });
  await dialog.getByRole("textbox", { name: "Mật khẩu" }).fill(PASSWORD);
  await dialog.getByRole("button", { name: "Xóa tài khoản" }).click();
  // Còn lịch chưa khám thì bị từ chối.
  await expect(dialog.getByText("lịch hẹn chưa khám")).toBeVisible();

  const { items } = await (await page.request.get(`${API}/appointments`)).json();
  for (const item of items) await page.request.post(`${API}/appointments/${item.code}/cancel`, { headers, data: { reason: null } });
  await dialog.getByRole("button", { name: "Xóa tài khoản" }).click();
  await expect(page).toHaveURL(`${ORIGIN}/`);
  expect((await (await page.request.get(`${API}/me`)).json()).me).toBeNull();
});
