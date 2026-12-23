// Night lighting in the designer (TASKS.md #1): a view switch, not part of the design.
const { test, expect, axeViolations } = require("./fixtures");

// Mean brightness of the 3D canvas, 0-255, from a screenshot (WebGL pixels cannot be read back directly).
async function brightness(page) {
  const png = await page.locator(".stage canvas").screenshot();
  return page.evaluate(async (b64) => {
    const img = new Image();
    img.src = `data:image/png;base64,${b64}`;
    await img.decode();
    const c = Object.assign(document.createElement("canvas"), { width: img.width, height: img.height });
    const g = c.getContext("2d");
    g.drawImage(img, 0, 0);
    const d = g.getImageData(0, 0, c.width, c.height).data;
    let sum = 0;
    for (let i = 0; i < d.length; i += 4) sum += (d[i] + d[i + 1] + d[i + 2]) / 3;
    return sum / (d.length / 4);
  }, png.toString("base64"));
}

test("תאורת לילה: מתג במקלדת, החדר מתעמעם, ונגיש", async ({ page }) => {
  await page.goto("/designer.html?category=wardrobe");
  await page.locator("#panel h1").waitFor();
  const light = page.getByRole("button", { name: "תאורה" });
  await expect(light).toHaveAttribute("aria-pressed", "false");
  await page.waitForTimeout(500);
  const day = await brightness(page);

  await light.focus();
  await page.keyboard.press("Enter");
  await expect(light).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator(".stage")).toHaveClass(/night/);
  await page.waitForTimeout(900);  // the fade takes 0.6 s
  expect(await brightness(page)).toBeLessThan(day * 0.8);
  expect(await axeViolations(page, { exclude: ["canvas"] })).toEqual([]);

  // A view setting: switching steps or editing keeps it on, and the design does not change.
  await page.locator('[data-act="next"]').click();
  await expect(light).toHaveAttribute("aria-pressed", "true");

  await light.click();
  await expect(light).toHaveAttribute("aria-pressed", "false");
  await expect(page.locator(".stage")).not.toHaveClass(/night/);
});

test("תאורת לילה: בלי אנימציה כשמבקשים להפחית תנועה", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/designer.html?category=wardrobe");
  await page.locator("#panel h1").waitFor();
  await page.waitForTimeout(400);
  const day = await brightness(page);
  await page.getByRole("button", { name: "תאורה" }).click();
  await page.waitForTimeout(80);  // a few frames, far less than the 0.6 s fade
  expect(await brightness(page)).toBeLessThan(day * 0.8);
});
