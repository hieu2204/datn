import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import path from "node:path";
import { test as base, expect, type BrowserContextOptions, type Page } from "@playwright/test";

const root = path.resolve(__dirname, "../../..");
const apiDir = path.join(root, "apps/api");
export const ORIGIN = "http://localhost:3100";
export const API = `${ORIGIN}/api/v1`;

interface Seed {
  password: string;
  accounts: { id: string; email: string; full_name: string; role: string }[];
}
const seed = JSON.parse(readFileSync(path.join(root, "an-tam-data/seed/accounts.json"), "utf8")) as Seed;
export const PASSWORD = seed.password;

export type Who = "acc-an" | "acc-binh" | "acc-khoa" | "acc-du" | "acc-letan" | "acc-bs-minh" | "acc-bs-lan" | "acc-admin";
export function emailOf(who: Who): string {
  const account = seed.accounts.find(({ id }) => id === who);
  if (!account) throw new Error(`Không có tài khoản ${who} trong seed`);
  return account.email;
}

/** Bệnh nhân và nhân viên đăng nhập ở hai địa chỉ riêng. */
export function loginRequest(who: Who): { url: string; data: Record<string, unknown> } {
  const data = { email: emailOf(who), password: PASSWORD };
  const isStaff = seed.accounts.find(({ id }) => id === who)?.role !== "patient";
  return isStaff ? { url: `${API}/auth/staff/login`, data } : { url: `${API}/auth/login`, data: { ...data, remember: false } };
}

/** Đưa CSDL demo về đầu buổi: 07:40 ngày Lê Minh có ca sáng, giờ 09:00 còn trống. */
export function demoReset(): void {
  execFileSync(path.join(apiDir, ".venv/Scripts/python.exe"), ["-m", "app.seed", "demo-reset"], {
    cwd: apiDir,
    env: { ...process.env, PYTHONUTF8: "1" },
    stdio: "pipe",
  });
}

interface OpenOptions extends BrowserContextOptions {
  /** Mã HTTP lỗi mà kịch bản cố ý gây ra; mã khác vẫn làm test đỏ. */
  expectHttp?: number[];
}
type Open = (who: Who | null, options?: OpenOptions) => Promise<Page>;

/** `open(who)` mở một trình duyệt riêng đã đăng nhập. Mọi lỗi console, lỗi JS và phản hồi 5xx làm test đỏ. */
export const test = base.extend<{ open: Open }>({
  open: async ({ browser, trace }, provide) => {
    const tracing = trace !== "off";
    const problems: string[] = [];
    const contexts: { close(): Promise<void> }[] = [];
    await provide(async (who, { expectHttp = [], ...options } = {}) => {
      const context = await browser.newContext(options);
      contexts.push(context);
      context.on("page", (page) => watch(page, problems, expectHttp, tracing));
      if (who) {
        const { url, data } = loginRequest(who);
        const response = await context.request.post(url, { headers: { Origin: ORIGIN }, data });
        expect(response.status(), `đăng nhập ${who}`).toBe(200);
      }
      return context.newPage();
    });
    for (const context of contexts) await context.close();
    expect(problems, "lỗi console, lỗi JS hoặc 5xx").toEqual([]);
  },
});

function watch(page: Page, problems: string[], expectHttp: number[], tracing: boolean) {
  const at = () => new URL(page.url() === "about:blank" ? ORIGIN : page.url()).pathname;
  page.on("pageerror", (error) => problems.push(`${at()} pageerror: ${error.message}`));
  page.on("console", (message) => {
    if (message.type() !== "error") return;
    const status = Number(/status of (\d{3})/.exec(message.text())?.[1]);
    if (expectHttp.includes(status)) return;
    // Bộ ghi trace của Playwright chèn mã vào khung thư và bị sandbox chặn đúng như thiết kế.
    // chat-luong.spec.ts mở thư khi tắt trace để chắc rằng thư không tự gây ra lỗi này.
    if (tracing && message.text().includes("Blocked script execution in 'about:srcdoc'")) return;
    problems.push(`${at()} console: ${message.text()} ${message.location().url}`);
  });
  page.on("response", (response) => {
    if (response.status() >= 500) problems.push(`${at()} ${response.status()} ${response.url()}`);
  });
}

export { expect };

/** Ngày hiện tại (yyyy-mm-dd) theo đồng hồ demo. */
export async function demoDay(page: Page): Promise<string> {
  const { server_now: now } = (await (await page.request.get(`${API}/health`)).json()) as { server_now: string };
  return now.slice(0, 10);
}

export async function fillLogin(page: Page, who: Who) {
  const dialog = page.getByTestId("login-dialog");
  await dialog.getByLabel("Email").fill(emailOf(who));
  await dialog.getByLabel("Mật khẩu", { exact: true }).fill(PASSWORD);
  await dialog.getByRole("button", { name: "Đăng nhập" }).click();
}

/** Từ bước 2 đã giữ được giờ tới lúc có mã lịch. */
export async function finishBooking(page: Page, reason?: string): Promise<string> {
  if (reason) await page.getByTestId("booking-reason").fill(reason);
  await page.getByTestId("to-step-4").click();
  await page.getByTestId("confirm-booking").click();
  await expect(page.getByRole("heading", { name: "Đặt lịch thành công" })).toBeVisible();
  return (await page.getByTestId("appointment-code").innerText()).trim();
}

/** Thư mới nhất gửi tới `email` có tiêu đề khớp. Cần chạy hệ thống với MAIL_MODE=outbox. */
export async function readMail(page: Page, email: string, subject: RegExp): Promise<{ text: string; html: string }> {
  const list = await page.request.get(`${API}/dev/mailbox`, { params: { email } });
  expect(list.status(), "hộp thư chỉ mở khi MAIL_MODE=outbox").toBe(200);
  const { items } = (await list.json()) as { items: { id: string; subject: string }[] };
  const found = items.find((item) => subject.test(item.subject));
  expect(found, `chưa có thư gửi tới ${email}`).toBeDefined();
  return (await (await page.request.get(`${API}/dev/mailbox/${found!.id}`)).json()) as { text: string; html: string };
}

export const slot = (page: Page, time: string) => page.getByTestId(`slot-${time.replace(":", "")}`);
export const bookingUrl = (doctor: string, day: string) => `/dat-lich?buoc=2&bac-si=${doctor}&ngay=${day}`;
