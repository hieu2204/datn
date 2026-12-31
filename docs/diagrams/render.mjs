// Xuất mọi tệp svg/*.svg thành png/*.png (gấp đôi độ phân giải) bằng Chromium của Playwright.
// Chạy từ gốc dự án: node docs/diagrams/render.mjs [tên-tệp-bắt-đầu-bằng]
import { readdirSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const require = createRequire(join(here, "../../apps/web/package.json"));
const { chromium } = require("@playwright/test");

const prefix = process.argv[2] ?? "";
const names = readdirSync(join(here, "svg")).filter((n) => n.endsWith(".svg") && n.startsWith(prefix));
const browser = await chromium.launch({ channel: "chrome" }); // máy không tải Chromium riêng, dùng Chrome như playwright.config.ts
const page = await browser.newPage({ deviceScaleFactor: 2 });
for (const name of names) {
  const svg = readFileSync(join(here, "svg", name), "utf-8");
  await page.setContent(`<html><body style="margin:0;background:#fff">${svg}</body></html>`);
  await page.locator("svg").first().screenshot({ path: join(here, "png", name.replace(/svg$/, "png")) });
}
await browser.close();
console.log(`Đã xuất ${names.length} ảnh`);
