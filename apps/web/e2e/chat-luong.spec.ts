import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";
import { API, demoDay, demoReset, emailOf, expect, ORIGIN, test, type Who } from "./helpers";

// Nhiều trang nên ghi trace rất tốn RAM; bộ ghi cũng tự gây lỗi console trong khung thư (xem helpers.ts).
test.use({ trace: "off" });
test.beforeAll(demoReset);

const guestPages = [
  "/",
  "/chuyen-khoa",
  "/chuyen-khoa/tim-mach",
  "/bac-si",
  "/bac-si/le-minh",
  "/bac-si/le-minh/danh-gia",
  "/bang-gia",
  "/cam-nang",
  "/huong-dan/bhyt",
  "/huong-dan/quy-trinh",
  "/ho-tro",
  "/dieu-khoan",
  "/bao-mat",
  "/hop-thu-demo",
  "/dang-nhap",
  "/nhan-vien/dang-nhap",
  "/dang-ky",
  "/xac-thuc-otp?muc-dich=dang-ky",
  "/quen-mat-khau",
  "/dat-lai-mat-khau",
  "/tro-ly",
  "/dat-lich",
  "/dat-lich?khoa=tim-mach",
  "/ui",
  "/khong-co-trang-nay",
];

/** Trang của từng vai trò. Trang cần mã lịch hoặc bài viết được điền lúc chạy. */
async function pagesOf(who: Who | null, page: Page): Promise<string[]> {
  if (who === null) {
    const { items } = await (await page.request.get(`${API}/articles`)).json();
    return [...guestPages, `/cam-nang/${items[0].slug}`];
  }
  if (who === "acc-an") {
    const list = async (tab: string) => (await (await page.request.get(`${API}/appointments?tab=${tab}`)).json()).items as { code: string }[];
    const upcoming = (await list("upcoming"))[0]!.code;
    const done = (await list("completed"))[0]!.code;
    const day = await demoDay(page);
    const headers = { Origin: ORIGIN };
    await page.request.post(`${API}/holds`, { headers, data: { doctor_id: "le-minh", starts_at: `${day}T09:00:00+07:00`, replace: true } });
    return [
      "/tai-khoan",
      "/tai-khoan/lich-hen",
      "/tai-khoan/lich-hen?tab=completed",
      `/tai-khoan/lich-hen/${upcoming}`,
      `/tai-khoan/lich-hen/${done}`,
      `/tai-khoan/lich-hen/${done}/danh-gia`,
      `/tai-khoan/lich-hen/${upcoming}/doi-lich`,
      `/dat-lich/thanh-cong/${upcoming}`,
      "/tai-khoan/ho-so",
      "/tai-khoan/thong-bao",
      "/tai-khoan/cai-dat",
      `/dat-lich?buoc=2&bac-si=le-minh&ngay=${day}`,
      "/dat-lich?buoc=3&bac-si=le-minh",
      "/dat-lich?buoc=4&bac-si=le-minh",
    ];
  }
  if (who === "acc-letan") return ["/le-tan", "/le-tan/can-xu-ly", "/le-tan/hang-doi", "/le-tan/check-in", "/le-tan/dat-ho", "/le-tan/tra-cuu", "/le-tan/lich-bac-si"];
  if (who === "acc-bs-minh") return ["/bs", "/bs/tuan"];
  return ["/quan-tri", "/quan-tri/bac-si", "/quan-tri/bang-gia", "/quan-tri/tai-khoan", "/quan-tri/nhat-ky", "/nhan-vien/doi-mat-khau", "/quan-tri/danh-gia", "/quan-tri/tri-thuc", "/quan-tri/log-ai", "/quan-tri/cai-dat"];
}

/** Chờ dữ liệu về và khung xương biến mất. */
async function settle(page: Page) {
  // /ui trưng bày sẵn cả khung xương.
  if (new URL(page.url()).pathname === "/ui") return;
  await page.waitForLoadState("load");
  await page.waitForLoadState("networkidle").catch(() => undefined);
  await expect(page.locator('main [aria-busy="true"]')).toHaveCount(0);
}

const roles: { name: string; who: Who | null }[] = [
  { name: "khách", who: null },
  { name: "bệnh nhân", who: "acc-an" },
  { name: "lễ tân", who: "acc-letan" },
  { name: "bác sĩ", who: "acc-bs-minh" },
  { name: "admin", who: "acc-admin" },
];

for (const { name, who } of roles) {
  for (const theme of ["light", "dark"] as const) {
    test(`axe và cuộn ngang: ${name}, ${theme}`, async ({ open }) => {
      test.setTimeout(230_000);
      const page = await open(who, { expectHttp: [404] });
      await page.addInitScript((value) => localStorage.setItem("antam-theme", value), theme);
      const targets = await pagesOf(who, page);
      const bad: string[] = [];
      for (const target of targets) {
        await page.setViewportSize({ width: 1440, height: 900 });
        await page.goto(target);
        await settle(page);
        if (target !== "/ui") expect(await page.locator("h1").count(), `${target} có đúng một h1`).toBe(1);
        for (const width of [1440, 375]) {
          await page.setViewportSize({ width, height: 812 });
          const { violations } = await new AxeBuilder({ page }).analyze();
          for (const { id, impact, nodes } of violations) {
            if (impact === "serious" || impact === "critical") bad.push(`axe ${target} ${width}px ${id}: ${nodes.slice(0, 3).map((node) => node.target.join(" ")).join(" | ")}`);
          }
        }
        for (const width of [360, 768, 1024, 1280]) {
          await page.setViewportSize({ width, height: 800 });
          const wide = await page.evaluate(() => {
            const limit = document.documentElement.clientWidth;
            if (document.documentElement.scrollWidth <= limit) return null;
            return [...document.querySelectorAll("body *")]
              .filter((node) => node.getBoundingClientRect().right > limit + 1)
              .slice(0, 3)
              .map((node) => `${node.tagName}.${String(node.className).slice(0, 60)}`)
              .join(" | ");
          });
          if (wide !== null) bad.push(`cuộn ngang ${target} ${width}px: ${wide}`);
        }
      }
      expect(bad).toEqual([]);
    });
  }
}

test("không liên kết nội bộ nào hỏng", async ({ open }) => {
  test.setTimeout(235_000);
  const broken: string[] = [];
  const checked = new Set<string>();
  // Mở thật tối đa ba trang mỗi kiểu đường dẫn để lấy liên kết; mọi đường dẫn đều được gọi thử.
  const opened = new Map<string, number>();
  const kindOf = (path: string) =>
    path
      .split("?")[0]!
      .replace(/^\/(bac-si|chuyen-khoa|cam-nang)\/[^/]+/, "/$1/*")
      .replace(/BK-[^/]+/, "*");
  for (const { who } of roles) {
    const page = await open(who, { expectHttp: [404] });
    const queue = (await pagesOf(who, page)).filter((path) => path !== "/khong-co-trang-nay" && path !== "/ui");
    const seen = new Set(queue);
    while (queue.length > 0) {
      const target = queue.shift()!;
      const key = `${who}${kindOf(target)}`;
      if (!checked.has(target)) {
        checked.add(target);
        const response = await page.request.get(ORIGIN + target);
        if (response.status() !== 200) broken.push(`${response.status()} ${target}`);
        // Trang danh mục trả 200 ngay khi bắt đầu chảy, nên hỏi thêm API xem dữ liệu có thật không.
        const record = /^\/(bac-si|chuyen-khoa|cam-nang)\/([^/?]+)/.exec(target);
        if (record) {
          const api = { "bac-si": "doctors", "chuyen-khoa": "departments", "cam-nang": "articles" }[record[1]!];
          const status = (await page.request.get(`${API}/${api}/${record[2]}`)).status();
          if (status !== 200) broken.push(`API ${status} ${target}`);
        }
      }
      if ((opened.get(key) ?? 0) >= 3) continue;
      opened.set(key, (opened.get(key) ?? 0) + 1);
      await page.goto(target);
      await settle(page);
      if (await page.getByText(/Không tìm thấy trang|Không tìm thấy dữ liệu/).count()) broken.push(`rỗng ${target}`);
      const hrefs = await page.locator("a[href]").evaluateAll((links) => links.map((link) => (link as HTMLAnchorElement).href));
      for (const href of new Set(hrefs)) {
        const url = new URL(href);
        // Nguồn trích dẫn ở trang ngoài không kiểm: test không được gọi ra Internet.
        if (url.origin !== ORIGIN) continue;
        if (url.hash && url.pathname === new URL(page.url()).pathname) {
          const id = decodeURIComponent(url.hash.slice(1));
          if (!(await page.evaluate((value) => document.getElementById(value) !== null, id))) broken.push(`neo ${url.hash} ở ${target}`);
        }
        const path = url.pathname + url.search;
        if (!seen.has(path)) {
          seen.add(path);
          queue.push(path);
        }
      }
    }
  }
  console.log(`Đã gọi ${checked.size} đường dẫn, mở ${[...opened.values()].reduce((sum, count) => sum + count, 0)} trang`);
  expect([...new Set(broken)]).toEqual([]);
});

test("mở thư trong hộp thư giả không gây lỗi console", async ({ open }) => {
  const page = await open(null);
  const sent = await page.request.post(`${API}/auth/send-otp`, { headers: { Origin: ORIGIN }, data: { email: emailOf("acc-binh"), purpose: "login" } });
  expect(sent.status()).toBe(202);
  await page.goto("/hop-thu-demo");
  await page.getByRole("region", { name: "Danh sách thư" }).getByRole("button").filter({ hasText: emailOf("acc-binh") }).first().click();
  await expect(page.locator('iframe[title^="Nội dung thư"]')).toBeVisible();
  await page.waitForTimeout(1_000);
});
