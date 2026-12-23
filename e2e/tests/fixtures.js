// Shared fixtures: point the static frontend at the test backend, axe scans, admin sign-in.
const base = require("@playwright/test");
const AxeBuilder = require("@axe-core/playwright").default;

const API = process.env.E2E_API;
const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

const test = base.test.extend({
  page: async ({ page }, use) => {
    // frontend/js/env.js is rewritten at deploy time; here it points at the test backend.
    await page.route("**/js/env.js", (route) => route.fulfill({
      contentType: "application/javascript", body: `window.APP_CONFIG = { apiUrl: "${API}" };` }));
    await use(page);
  },
});

/** WCAG 2.2 AA violations on the current page, as short readable lines (empty when the page passes). */
async function axeViolations(page, { exclude = [] } = {}) {
  // Judge the settled colours, not a frame in the middle of a transition.
  await page.evaluate(() => Promise.allSettled(document.getAnimations().map((a) => a.finished)));
  let builder = new AxeBuilder({ page }).withTags(TAGS);
  for (const sel of exclude) builder = builder.exclude(sel);
  const { violations } = await builder.analyze();
  return violations.map((v) => `${v.impact} ${v.id}: ${v.help} → ${v.nodes.slice(0, 3).map((n) => n.target.join(" ")).join(" | ")}`);
}

/** An access token for the e2e admin, signed by fake-supabase.js, plus the profile the backend makes for it. */
async function adminSession(request) {
  const res = await request.get(`${process.env.E2E_AUTH}/e2e/token?email=${encodeURIComponent(process.env.E2E_ADMIN_EMAIL)}`);
  base.expect(res.ok()).toBeTruthy();
  const session = await res.json();
  const me = await request.get(`${API}/api/v1/auth/me`, { headers: { Authorization: `Bearer ${session.access_token}` } });
  base.expect(me.ok()).toBeTruthy();
  return { session, user: await me.json() };
}

/** Signs the page in as admin: a stored Supabase session, and a stub of the Supabase library that serves it. */
async function loginAsAdmin(page) {
  const { session, user } = await adminSession(page.request);
  await page.addInitScript(([s, u]) => {
    localStorage.setItem("sb-e2e-auth-token", JSON.stringify(s));
    localStorage.setItem("user", u);
    const stored = () => JSON.parse(localStorage.getItem("sb-e2e-auth-token") || "null");
    window.supabase = { createClient: () => ({ auth: {
      getSession: async () => ({ data: { session: stored() }, error: null }),
      signOut: async () => { localStorage.removeItem("sb-e2e-auth-token"); return { error: null }; },
    } }) };
  }, [session, JSON.stringify(user)]);
}

module.exports = { test, expect: base.expect, axeViolations, adminSession, loginAsAdmin, API };
