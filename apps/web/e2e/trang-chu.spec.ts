import { expect, test } from "./helpers";

const visible = (number: number) => `hero-slide-${number}`;

test("banner: bốn ảnh, chuyển bằng nút và chấm; giảm chuyển động thì không tự chạy", async ({ open }) => {
  const page = await open(null);
  await page.goto("/");
  await expect(page.getByTestId(visible(1))).toBeVisible();
  await page.getByRole("button", { name: "Ảnh sau" }).click();
  await expect(page.getByTestId(visible(2))).toBeVisible();
  await expect(page.getByTestId(visible(1))).toBeHidden();
  await page.getByRole("button", { name: "Ảnh 4" }).click();
  await expect(page.getByTestId(visible(4))).toBeVisible();
  await page.getByRole("button", { name: "Ảnh sau" }).click();
  await expect(page.getByTestId(visible(1))).toBeVisible();
  await expect(page.getByRole("button", { name: /trình chiếu/ })).toHaveCount(0);
});

test("banner tự chuyển, dừng được; khối phía dưới hiện ra khi cuộn tới", async ({ open }) => {
  test.setTimeout(90_000);
  const page = await open(null, { reducedMotion: "no-preference" });
  await page.goto("/");
  await expect(page.getByTestId(visible(2))).toBeVisible({ timeout: 12_000 });
  await page.getByRole("button", { name: "Dừng trình chiếu" }).click();
  await page.mouse.move(0, 0);
  // Đọc chấm đang chọn: lúc chuyển mờ có hai lời dẫn cùng hiện.
  const current = page.locator('button[aria-current="true"][aria-label^="Ảnh"]');
  const chosen = await current.getAttribute("aria-label");
  await page.waitForTimeout(7_000);
  await expect(current).toHaveAttribute("aria-label", chosen!);

  const heading = page.getByRole("heading", { name: "Vì sao chọn An Tâm" });
  const header = heading.locator("xpath=../..");
  await expect(header).toHaveCSS("opacity", "0");
  await heading.scrollIntoViewIfNeeded();
  await expect(header).toHaveCSS("opacity", "1");
});
