import { bookingUrl, demoDay, demoReset, expect, finishBooking, ORIGIN, slot, test } from "./helpers";

const NEW_EMAIL = "le-tan-moi@antam.example";
const NEW_PASSWORD = "matkhaumoi2026";

test("thêm khoa và bác sĩ mới, người bệnh thấy ngay", async ({ open }) => {
  demoReset();
  const admin = await open("acc-admin");
  await admin.goto("/quan-tri/bac-si");
  await admin.getByRole("tab", { name: "Chuyên khoa" }).click();
  await admin.getByTestId("them-khoa").click();
  const department = admin.getByRole("dialog", { name: "Thêm khoa" });
  await department.getByLabel("Tên khoa").fill("Nội tiết thử");
  await department.getByLabel("Vị trí").fill("Tầng 2, nhà A");
  await department.getByLabel("Mô tả").fill("Khám đái tháo đường và tuyến giáp");
  await department.getByRole("button", { name: "Thêm khoa" }).click();
  await expect(department).toBeHidden();
  await expect(admin.getByRole("button", { name: "Sửa khoa Nội tiết thử" })).toBeVisible();

  await admin.getByRole("tab", { name: "Bác sĩ" }).click();
  await admin.getByTestId("them-bac-si").click();
  const doctor = admin.getByRole("dialog", { name: "Thêm bác sĩ" });
  await doctor.getByLabel("Họ và tên").fill("Trần Thử Nghiệm");
  await doctor.getByLabel("Chuyên khoa").click();
  await admin.getByRole("option", { name: "Nội tiết thử" }).click();
  await doctor.getByLabel("Số năm kinh nghiệm").fill("5");
  await doctor.getByLabel("Phí khám (đồng)").fill("250000");
  await doctor.getByLabel("Phòng khám").fill("Phòng 201");
  await doctor.getByRole("button", { name: "Thêm bác sĩ" }).click();
  await expect(doctor).toBeHidden();
  await expect(admin.getByRole("table").getByText("BS Trần Thử Nghiệm")).toBeVisible();

  // Tải ảnh: trình duyệt thu nhỏ, máy chủ nén lại và trang công khai hiện được.
  await admin.getByRole("button", { name: "Sửa BS Trần Thử Nghiệm" }).click();
  const editor = admin.getByRole("dialog", { name: "Sửa thông tin bác sĩ" });
  await editor.getByTestId("anh-bac-si").setInputFiles("public/images/doctors/le-minh.webp");
  await expect(editor.getByRole("button", { name: "Đổi ảnh" })).toBeVisible();
  await admin.keyboard.press("Escape");

  const guest = await open(null, { expectHttp: [401] });
  await guest.goto("/chuyen-khoa/noi-tiet-thu");
  await expect(guest.getByRole("heading", { level: 1 })).toContainText("Nội tiết thử");
  await expect(guest.getByText("BS Trần Thử Nghiệm").first()).toBeVisible();
  const photo = guest.locator('img[src*="/api/v1/media/doctors/"]').first();
  await expect(photo).toBeVisible();
  await expect.poll(() => photo.evaluate((image: HTMLImageElement) => image.naturalWidth)).toBeGreaterThan(0);
});

test("tạo nhân viên, đổi mật khẩu tạm, khóa tài khoản và xem lại trong nhật ký", async ({ open }) => {
  demoReset();
  const admin = await open("acc-admin", { expectHttp: [400] });
  await admin.goto("/quan-tri/tai-khoan");
  await admin.getByRole("button", { name: "Thêm nhân viên" }).click();
  const form = admin.getByRole("dialog", { name: "Thêm nhân viên" });
  await form.getByLabel("Họ và tên").fill("Lê Thị Mới");
  await form.getByLabel("Email công việc").fill("letan@antam.example");
  await form.getByRole("button", { name: "Tạo và lấy mật khẩu tạm" }).click();
  await expect(form.getByText("Email này đã có tài khoản")).toBeVisible();
  await form.getByLabel("Email công việc").fill(NEW_EMAIL);
  await form.getByRole("button", { name: "Tạo và lấy mật khẩu tạm" }).click();
  const temporary = (await admin.getByTestId("temporary-password").innerText()).trim();
  expect(temporary).toMatch(/^\w{4}-\w{4}-\w{4}$/);
  await admin.getByRole("button", { name: "Tôi đã lưu" }).click();
  await expect(admin.getByRole("table").getByText("Chờ đổi mật khẩu tạm")).toBeVisible();

  const staff = await open(null, { expectHttp: [401, 403] });
  await staff.goto("/nhan-vien/dang-nhap");
  await staff.getByLabel("Email công việc").fill(NEW_EMAIL);
  await staff.getByLabel("Mật khẩu", { exact: true }).fill(temporary);
  await staff.getByRole("button", { name: "Đăng nhập", exact: true }).click();
  await expect(staff).toHaveURL(`${ORIGIN}/nhan-vien/doi-mat-khau`);
  await staff.goto("/le-tan");
  await expect(staff).toHaveURL(`${ORIGIN}/nhan-vien/doi-mat-khau`);
  await staff.getByLabel("Mật khẩu tạm được cấp").fill(temporary);
  await staff.getByLabel("Mật khẩu mới", { exact: true }).fill(NEW_PASSWORD);
  await staff.getByLabel("Nhập lại mật khẩu mới").fill(NEW_PASSWORD);
  await staff.getByRole("button", { name: "Đổi mật khẩu", exact: true }).click();
  await expect(staff).toHaveURL(`${ORIGIN}/le-tan`);
  await expect(staff.getByRole("heading", { level: 1 })).toBeVisible();

  await admin.getByLabel("Tìm tài khoản").fill("le thi moi");
  await admin.getByRole("button", { name: "Tìm", exact: true }).click();
  await admin.getByRole("button", { name: "Quản lý Lê Thị Mới" }).first().click();
  await admin.getByRole("button", { name: "Khóa tài khoản" }).click();
  await admin.getByRole("dialog", { name: /Khóa tài khoản của/ }).getByRole("button", { name: "Khóa tài khoản" }).click();
  await expect(admin.getByRole("button", { name: "Mở khóa tài khoản" })).toBeVisible();
  await admin.keyboard.press("Escape");
  await expect(admin.getByRole("table").getByText("Đã khóa", { exact: true })).toBeVisible();
  await staff.goto("/le-tan");
  await expect(staff).toHaveURL(/\/nhan-vien\/dang-nhap/);

  await admin.goto("/quan-tri/nhat-ky");
  const log = admin.getByRole("table", { name: "Nhật ký thao tác" });
  await expect(log.getByText("Khóa tài khoản", { exact: true })).toBeVisible();
  await expect(log.getByText("Tạo tài khoản", { exact: true })).toBeVisible();
  await expect(log.getByText("Lê Thị Mới").first()).toBeVisible();
});

test("sửa bảng giá thì trang công khai đổi theo", async ({ open }) => {
  demoReset();
  const admin = await open("acc-admin");
  await admin.goto("/quan-tri/bang-gia");
  await admin.getByRole("button", { name: "Thêm dịch vụ" }).click();
  const form = admin.getByRole("dialog", { name: "Thêm dịch vụ" });
  await form.getByLabel("Mã dịch vụ").fill("kb-thu");
  await form.getByLabel("Tên dịch vụ").fill("Khám thử nghiệm");
  await form.getByLabel("Giá (đồng)").fill("123000");
  await form.getByRole("button", { name: "Thêm dịch vụ" }).click();
  await expect(admin.getByRole("table").getByText("KB-THU")).toBeVisible();
  const guest = await open(null);
  await guest.goto("/bang-gia");
  await expect(guest.getByText("Khám thử nghiệm").filter({ visible: true }).first()).toBeVisible();
  await admin.getByRole("button", { name: "Xóa Khám thử nghiệm" }).first().click();
  await admin.getByRole("button", { name: "Xóa dịch vụ" }).click();
  await expect(admin.getByRole("table").getByText("KB-THU")).toHaveCount(0);
});

test("ngừng nhận khám được cảnh báo; lễ tân hủy hộ thì bệnh nhân thấy lý do", async ({ open }) => {
  demoReset();
  const patient = await open("acc-an");
  const day = await demoDay(patient);
  await patient.goto(bookingUrl("le-minh", day));
  await slot(patient, "09:00").click();
  await patient.getByTestId("to-step-3").click();
  const code = await finishBooking(patient);

  const admin = await open("acc-admin", { expectHttp: [409] });
  await admin.goto("/quan-tri/bac-si");
  await admin.getByLabel("Tìm bác sĩ").fill("le minh");
  await admin.getByRole("button", { name: "Tìm", exact: true }).click();
  await admin.getByTestId("sua-le-minh").click();
  await admin.getByLabel("Đang nhận khám").click();
  await admin.getByRole("button", { name: "Lưu thông tin" }).click();
  await expect(admin.getByTestId("affected-appointments").getByText(code)).toBeVisible();
  await expect(admin.getByRole("button", { name: "Vẫn ngừng nhận khám" })).toBeVisible();

  const desk = await open("acc-letan");
  await desk.goto("/le-tan");
  const row = desk.getByRole("row").filter({ hasText: code });
  await row.getByTestId("action-cancel").click();
  const dialog = desk.getByRole("dialog");
  await expect(dialog.getByRole("button", { name: "Hủy lịch" })).toBeDisabled();
  await dialog.getByLabel("Lý do hủy").fill("Bác sĩ nghỉ đột xuất");
  await dialog.getByRole("button", { name: "Hủy lịch" }).click();
  await expect(row.getByText("Đã hủy")).toBeVisible();

  await patient.goto(`/tai-khoan/lich-hen/${code}`);
  await expect(patient.getByText("Bác sĩ nghỉ đột xuất").filter({ visible: true }).first()).toBeVisible();
});
