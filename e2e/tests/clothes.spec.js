// Sample clothes in the designer (TASKS.md #3): a show/hide view switch for scale, not part of the design.
const { test, expect, axeViolations } = require("./fixtures");

/** Mean per-pixel difference (0-255) between two PNG screenshots of the same size. */
async function difference(page, a, b) {
  return page.evaluate(async ([a64, b64]) => {
    const pixels = async (b64) => {
      const img = new Image();
      img.src = `data:image/png;base64,${b64}`;
      await img.decode();
      const c = Object.assign(document.createElement("canvas"), { width: img.width, height: img.height });
      const g = c.getContext("2d");
      g.drawImage(img, 0, 0);
      return g.getImageData(0, 0, c.width, c.height).data;
    };
    const [p, q] = await Promise.all([pixels(a64), pixels(b64)]);
    let sum = 0;
    for (let i = 0; i < p.length; i += 4) sum += Math.abs(p[i] - q[i]) + Math.abs(p[i + 1] - q[i + 1]) + Math.abs(p[i + 2] - q[i + 2]);
    return sum / (p.length / 4) / 3;
  }, [a.toString("base64"), b.toString("base64")]);
}

test("בגדים לדוגמה: מתג הצג והסתר, במקלדת ובנגישות", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/designer.html?category=wardrobe");
  await page.locator("#panel h1").waitFor();
  const canvas = page.locator(".stage canvas");
  const button = page.getByRole("button", { name: "בגדים לדוגמה" });
  await expect(button).toHaveAttribute("aria-pressed", "false");
  await page.waitForTimeout(500);
  const empty = await canvas.screenshot();

  await button.focus();
  await page.keyboard.press("Enter");
  await expect(button).toHaveAttribute("aria-pressed", "true");
  await page.waitForTimeout(300);
  const dressed = await canvas.screenshot();
  expect(await difference(page, empty, dressed)).toBeGreaterThan(1);  // shirts and towels are drawn
  expect(await axeViolations(page, { exclude: ["canvas"] })).toEqual([]);

  // A view setting: it survives a step switch and the line drawing (where it is hidden).
  await page.locator('[data-act="next"]').click();
  await expect(button).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("button", { name: "קווים ומידות" }).click();  // hidden in the line drawing
  await page.getByRole("button", { name: "עץ", exact: true }).click();

  await button.click();
  await expect(button).toHaveAttribute("aria-pressed", "false");
  await page.locator('[data-act="prev"]').click();
  await page.waitForTimeout(300);
  expect(await difference(page, empty, await canvas.screenshot())).toBeLessThan(1);  // all gone again
  expect(errors).toEqual([]);
});

test("בגדים לדוגמה: גם בחדר ארונות", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/designer.html?category=walkin");
  await page.locator("#panel h1").waitFor();
  await page.getByRole("button", { name: "בגדים לדוגמה" }).click();
  await expect(page.getByRole("button", { name: "בגדים לדוגמה" })).toHaveAttribute("aria-pressed", "true");
  expect(errors).toEqual([]);
});
