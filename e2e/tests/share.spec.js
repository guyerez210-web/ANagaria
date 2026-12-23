// View-only share link (TASKS.md #10): created in the designer, opened by someone else, revoked.
const { test, expect, axeViolations } = require("./fixtures");

test("שיתוף: יצירת קישור במעצב, צפייה בלבד, וביטול", async ({ page, browser }) => {
  await page.goto("/designer.html?category=wardrobe");
  await page.locator("#panel h1").waitFor();
  await page.getByRole("button", { name: "שיתוף" }).click();
  const dialog = page.getByRole("dialog", { name: "שיתוף לצפייה בלבד" });
  await expect(dialog).toBeVisible();
  expect(await axeViolations(page, { exclude: ["canvas"] })).toEqual([]);

  await dialog.getByRole("button", { name: "יצירת קישור" }).click();
  const field = dialog.getByLabel("הקישור לשיתוף");
  await expect(field).toBeFocused();
  const url = await field.inputValue();
  expect(url).toMatch(/\/share\.html#[A-Za-z0-9_-]{40,}$/);
  await expect(dialog.getByRole("link", { name: "שליחה בוואטסאפ" })).toHaveAttribute("href", /^https:\/\/wa\.me\/\?text=/);
  expect(await axeViolations(page, { exclude: ["canvas"] })).toEqual([]);

  // Someone else opens the link in a fresh browser: no guest token, no account.
  const other = await browser.newContext({ locale: "he-IL" });
  const viewer = await other.newPage();
  await viewer.route("**/js/env.js", (r) => r.fulfill({ contentType: "application/javascript",
    body: `window.APP_CONFIG = { apiUrl: "${process.env.E2E_API}" };` }));
  await viewer.goto(url);
  await expect(viewer.getByRole("heading", { level: 1 })).toHaveText("שיתפו איתך עיצוב ארון");
  await expect(viewer.locator("#spec table")).toBeVisible();
  await expect(viewer.locator("#price")).not.toBeEmpty();
  await expect(viewer.getByRole("link", { name: "עצבו ארון משלכם" })).toHaveAttribute("href", "designer.html?category=wardrobe");
  for (const name of ["שמירה", "שיתוף", "הבא"]) await expect(viewer.getByRole("button", { name, exact: true })).toHaveCount(0);
  expect(await axeViolations(viewer, { exclude: ["canvas"] })).toEqual([]);

  // Keyboard: the 3D stage takes focus and the view controls are reachable.
  await viewer.locator(".share-stage").focus();
  await viewer.keyboard.press("ArrowLeft");
  await viewer.getByRole("button", { name: "קווים ומידות" }).click();
  await expect(viewer.getByRole("button", { name: "קווים ומידות" })).toHaveAttribute("aria-pressed", "true");

  await dialog.getByRole("button", { name: "ביטול הקישור" }).click();
  await expect(dialog).toBeHidden();
  await viewer.reload();
  await expect(viewer.getByRole("heading", { level: 1 })).toHaveText("הקישור לא פעיל");
  await expect(viewer.getByRole("alert")).toContainText("ביטל");
  expect(await axeViolations(viewer)).toEqual([]);
  await other.close();
});
