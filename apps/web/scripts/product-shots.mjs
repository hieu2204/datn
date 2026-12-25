// Chụp ảnh sản phẩm vào docs/anh-san-pham trên hệ thống đang chạy (scripts/start.ps1), dữ liệu demo sạch.
// Chạy trong apps/web: python ../../scripts/heavy.py -- node scripts/product-shots.mjs [sang|toi]
import { execFileSync } from "node:child_process";
import { mkdir, readFile } from "node:fs/promises";
import path from "node:path";
import { chromium } from "@playwright/test";
import sharp from "sharp";

const root = path.resolve(import.meta.dirname, "../../..");
const outDir = path.join(root, "docs/anh-san-pham");
const base = "http://localhost:3100";
const headers = { Origin: base };
const seed = JSON.parse(await readFile(path.join(root, "an-tam-data/seed/accounts.json"), "utf8"));
const accountOf = (id) => seed.accounts.find((account) => account.id === id);

const apiDir = path.join(root, "apps/api");
execFileSync(path.join(apiDir, ".venv/Scripts/python.exe"), ["-m", "app.seed", "demo-reset"], { cwd: apiDir, env: { ...process.env, PYTHONUTF8: "1" }, stdio: "inherit" });
await mkdir(outDir, { recursive: true });

const browser = await chromium.launch({ channel: "chrome", args: ["--disable-gpu"] });
try {
  const states = {};
  for (const who of [null, "acc-an", "acc-letan", "acc-bs-minh", "acc-admin"]) {
    const context = await browser.newContext();
    if (who) {
      const { email, role } = accountOf(who);
      const isPatient = role === "patient";
      const response = await context.request.post(`${base}/api/v1/auth/${isPatient ? "login" : "staff/login"}`, {
        headers,
        data: { email, password: seed.password, ...(isPatient && { remember: false }) },
      });
      if (!response.ok()) throw new Error(`Không đăng nhập được ${who}: ${response.status()}`);
    }
    states[who] = await context.storageState();
    await context.close();
  }

  // Dựng sẵn cuộc trò chuyện có thẻ đặt lịch; giữ chỗ này cũng dùng cho ảnh bước 2.
  const setup = await browser.newContext({ storageState: states["acc-an"], reducedMotion: "reduce", viewport: { width: 1440, height: 900 } });
  const chat = await setup.newPage();
  await chat.goto(`${base}/tro-ly`);
  await chat.getByTestId("chat-input").fill("Tôi hay đau ngực khi leo cầu thang, khoảng 1 tuần nay");
  await chat.getByTestId("chat-send").click();
  await chat.getByTestId("ai-triage-no").click();
  await chat.getByTestId("ai-dept-tim-mach").click();
  await chat.getByTestId("slot-0900").first().click();
  await chat.getByTestId("ai-booking-card").waitFor();
  const conversation = new URL(chat.url()).pathname + new URL(chat.url()).search;
  const { hold } = await (await setup.request.get(`${base}/api/v1/holds/current`)).json();
  const day = hold.starts_at.slice(0, 10);
  const { items: upcoming } = await (await setup.request.get(`${base}/api/v1/appointments?tab=upcoming`)).json();
  // Hội thoại riêng của khách cho ảnh cấp cứu, để không khóa hội thoại đặt lịch ở trên.
  await chat.goto(`${base}/tro-ly`);
  await chat.getByTestId("chat-input").fill("Bố tôi đau ngực dữ dội, vã mồ hôi, khó thở");
  await chat.getByTestId("chat-send").click();
  await chat.getByTestId("chat-locked").waitFor();
  const emergency = new URL(chat.url()).pathname + new URL(chat.url()).search;
  await setup.close();

  const shots = [
    { name: "trang-chu", who: null, url: "/", full: true },
    { name: "danh-sach-bac-si", who: null, url: "/bac-si" },
    { name: "ho-so-bac-si", who: null, url: "/bac-si/le-minh", full: true },
    { name: "dat-lich-buoc-2", who: "acc-an", url: `/dat-lich?buoc=2&bac-si=le-minh&ngay=${day}&gio=09:00`, full: true },
    { name: "tro-ly-ai", who: "acc-an", url: conversation, bottom: true },
    { name: "tro-ly-cap-cuu", who: "acc-an", url: emergency },
    { name: "chuyen-khoa", who: null, url: "/chuyen-khoa" },
    { name: "dang-nhap", who: null, url: "/dang-nhap" },
    { name: "dang-nhap-nhan-vien", who: null, url: "/nhan-vien/dang-nhap" },
    { name: "dat-lich-buoc-1", who: null, url: "/dat-lich?khoa=tim-mach" },
    { name: "lich-cua-toi", who: "acc-an", url: "/tai-khoan/lich-hen" },
    { name: "chi-tiet-lich-hen", who: "acc-an", url: `/tai-khoan/lich-hen/${upcoming[0].code}`, full: true },
    { name: "bac-si-hom-nay", who: "acc-bs-minh", url: "/bs" },
    { name: "log-ai", who: "acc-admin", url: "/quan-tri/log-ai" },
    { name: "cai-dat-admin", who: "acc-admin", url: "/quan-tri/cai-dat" },
    { name: "le-tan", who: "acc-letan", url: "/le-tan" },
    { name: "tong-quan-admin", who: "acc-admin", url: "/quan-tri", full: true },
  ];
  const only = process.argv[2];
  for (const [theme, themeName] of [["light", "sang"], ["dark", "toi"]].filter(([, name]) => !only || name === only)) {
    for (const width of [1440, 375]) {
      for (const { name, who, url, full = false, bottom = false } of shots) {
        const context = await browser.newContext({
          storageState: states[who],
          viewport: { width, height: width === 375 ? 812 : 900 },
          deviceScaleFactor: width === 375 ? 2 : 1,
          reducedMotion: "reduce",
          locale: "vi-VN",
          hasTouch: width === 375,
        });
        await context.addInitScript((value) => localStorage.setItem("antam-theme", value), theme);
        const page = await context.newPage();
        await page.goto(base + url, { waitUntil: "load" });
        await page.waitForLoadState("networkidle").catch(() => undefined);
        if (full) {
          // Kéo qua hết trang để ảnh tải trễ kịp hiện.
          const height = await page.evaluate(() => document.documentElement.scrollHeight);
          for (let y = 0; y < height; y += 700) {
            await page.evaluate((top) => window.scrollTo(0, top), y);
            await page.waitForTimeout(120);
          }
          await page.evaluate(() => window.scrollTo(0, 0));
          // Kéo cửa sổ dài bằng trang: thanh cố định nằm đúng mép dưới thay vì cắt ngang ảnh.
          await page.setViewportSize({ width, height });
        }
        if (bottom) await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
        await page.waitForTimeout(600);
        const file = path.join(outDir, `${name}-${width}-${themeName}.webp`);
        // WebP không nhận ảnh cao quá 16383px.
        await sharp(await page.screenshot(), { limitInputPixels: false })
          .resize({ height: 16_000, withoutEnlargement: true })
          .webp({ quality: 82 })
          .toFile(file);
        console.log(path.basename(file));
        await context.close();
      }
    }
  }
} finally {
  await browser.close();
}
