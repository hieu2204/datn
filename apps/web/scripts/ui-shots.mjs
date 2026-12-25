// Chụp /ui và các khung trang trên bản build, kiểm cuộn ngang và lỗi console.
// Chạy: python scripts/heavy.py -- npm --prefix apps/web run shots   (cần `next build` trước)
import { spawn } from "node:child_process";
import { mkdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import AxeBuilder from "@axe-core/playwright";
import { chromium } from "@playwright/test";

const webRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const outDir = path.join(webRoot, ".shots");
const port = Number(process.env.SHOTS_PORT ?? 3100);
const base = `http://localhost:${port}`;
const shells = ["patient", "receptionist", "admin", "auth"];
const problems = [];

/** Chụp không cần API: trả lời /me như với khách. */
const asGuest = (page) =>
  page.route("**/api/v1/me", (route) => route.fulfill({ json: { me: null, server_now: new Date().toISOString() } }));

async function open(page, target) {
  await page.goto(base + target, { waitUntil: "load" });
  await page.waitForTimeout(700);
}

await mkdir(outDir, { recursive: true });
// Gọi thẳng node để giữ đúng PID cần tắt.
const server = spawn(process.execPath, ["node_modules/next/dist/bin/next", "start", "-H", "localhost", "-p", String(port)], { cwd: webRoot, stdio: "inherit" });
let browser;
try {
  for (let attempt = 0; ; attempt += 1) {
    if (server.exitCode !== null) throw new Error("next start đã thoát");
    if (await fetch(`${base}/ui`).then((r) => r.ok, () => false)) break;
    if (attempt > 60) throw new Error("next start không trả lời");
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  browser = await chromium.launch({ channel: "chrome" });
  for (const theme of ["light", "dark"]) {
    for (const width of [1440, 375]) {
      const context = await browser.newContext({ viewport: { width, height: width === 375 ? 812 : 900 }, locale: "vi-VN", timezoneId: "America/New_York", hasTouch: width === 375 });
      await context.addInitScript((value) => localStorage.setItem("antam-theme", value), theme);
      const page = await context.newPage();
      await asGuest(page);
      const tag = `${theme}-${width}`;
      page.on("pageerror", (error) => problems.push(`${tag} pageerror: ${error.message}`));
      page.on("console", (message) => {
        // Trang của các gói khác có thể chưa có nên bỏ qua lỗi tải trước (_rsc).
        if (message.type() === "error" && !message.location().url.includes("_rsc=")) problems.push(`${tag} console: ${message.text()}`);
      });
      await open(page, "/ui");
      await page.screenshot({ path: path.join(outDir, `${tag}-dau-trang.png`) });
      for (const section of await page.locator("main section[id]").all()) {
        await section.scrollIntoViewIfNeeded();
        await section.screenshot({ path: path.join(outDir, `${tag}-${await section.getAttribute("id")}.png`), animations: "disabled" });
      }
      await page.locator("footer").scrollIntoViewIfNeeded();
      await page.waitForTimeout(400);
      await page.screenshot({ path: path.join(outDir, `${tag}-chan-trang.png`) });
      const axe = await new AxeBuilder({ page }).analyze();
      for (const violation of axe.violations) problems.push(`${tag} axe ${violation.impact} ${violation.id}: ${violation.nodes.slice(0, 4).map((node) => node.target.join(" ")).join(" | ")}`);
      // Lớp nổi: hộp thoại (kèm lỗi), ngăn kéo, danh sách chọn, lịch tháng, menu, thông báo.
      const shot = (name) => page.screenshot({ path: path.join(outDir, `${tag}-noi-${name}.png`) });
      const settle = () => page.waitForTimeout(350);
      const feedback = page.locator("#phan-hoi");
      await feedback.getByRole("button", { name: "Hủy lịch" }).click();
      await page.getByRole("dialog").getByRole("button", { name: "Hủy lịch" }).click();
      await page.getByRole("dialog").getByRole("alert").waitFor();
      await settle();
      await shot("xac-nhan");
      await page.keyboard.press("Escape");
      await settle();
      await feedback.getByRole("button", { name: "Lỗi API" }).click();
      await feedback.getByRole("button", { name: "Thông báo", exact: true }).click();
      await feedback.getByRole("button", { name: "Menu" }).click();
      await settle();
      await shot("menu-thong-bao");
      await page.keyboard.press("Escape");
      await page.locator("#bieu-mau").getByRole("combobox").click();
      await settle();
      await shot("danh-sach-chon");
      await page.keyboard.press("Escape");
      await page.locator("#bieu-mau").getByRole("button", { name: /Thứ Ba, 15/ }).click();
      await settle();
      await shot("lich-thang");
      await page.keyboard.press("Escape");
      if (width === 375) {
        await page.getByRole("button", { name: "Mở menu" }).click();
        await settle();
        await shot("menu-mobile");
      }
      for (const shell of shells) {
        await open(page, `/ui/khung/${shell}`);
        // Next đồng bộ usePathname theo pushState: xem được mục menu đang mở.
        const activePath = { patient: "/tai-khoan/lich-hen", receptionist: "/le-tan", admin: "/quan-tri" }[shell];
        if (activePath) await page.evaluate((value) => history.pushState(null, "", value), activePath);
        await page.waitForTimeout(150);
        await page.screenshot({ path: path.join(outDir, `${tag}-khung-${shell}.png`) });
      }
      await context.close();
    }
  }
  const context = await browser.newContext({ viewport: { width: 360, height: 740 } });
  const page = await context.newPage();
  await asGuest(page);
  for (const width of [360, 768, 1024, 1280]) {
    await page.setViewportSize({ width, height: 800 });
    for (const target of ["/ui", ...shells.map((shell) => `/ui/khung/${shell}`), "/khong-co-trang-nay"]) {
      await open(page, target);
      const overflow = await page.evaluate(() => {
        const limit = document.documentElement.clientWidth;
        if (document.documentElement.scrollWidth <= limit) return null;
        const wide = [...document.querySelectorAll("body *")].filter((node) => node.getBoundingClientRect().right > limit + 1);
        return wide.slice(0, 4).map((node) => `${node.tagName}.${String(node.className).slice(0, 60)}`);
      });
      if (overflow) problems.push(`Cuộn ngang ${width}px ${target}: ${overflow.join(" | ")}`);
    }
    await open(page, "/ui/khung/receptionist");
    await page.screenshot({ path: path.join(outDir, `nhan-vien-${width}.png`) });
  }
} finally {
  await browser?.close();
  server.kill();
}
console.log(problems.length ? problems.join("\n") : "Không có lỗi");
process.exitCode = problems.length ? 1 : 0;
