import { defineConfig } from "@playwright/test";

/**
 * Chạy trên hệ thống đang chạy bằng scripts/start.ps1 (web 3100, bản production). Các bài test tự gọi demo-reset.
 *   python ../../scripts/heavy.py -- npx --no-install playwright test [tệp]
 */
export default defineConfig({
  testDir: "e2e",
  outputDir: "test-results",
  workers: 1,
  fullyParallel: false,
  retries: 0,
  forbidOnly: true,
  timeout: 90_000,
  expect: { timeout: 10_000 },
  reporter: [["list"]],
  use: {
    baseURL: "http://localhost:3100",
    channel: "chrome",
    locale: "vi-VN",
    // Cố ý khác giờ Việt Nam: trang phải tính ngày giờ theo máy chủ.
    timezoneId: "America/New_York",
    viewport: { width: 1440, height: 900 },
    contextOptions: { reducedMotion: "reduce" },
    launchOptions: { args: ["--disable-gpu", "--disable-extensions"] },
    actionTimeout: 15_000,
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
  },
});
