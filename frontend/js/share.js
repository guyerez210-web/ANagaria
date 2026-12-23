// View-only page for a shared design (TASKS.md #10). The token is in the URL fragment, so it never reaches
// server logs or a Referer header; it is sent to the backend only in the API path. Nothing here can edit.
import { api } from "./api.js";
import { announce, esc, footer, header, money, specRows, specTable } from "./ui.js";
import { downloadDesignPdf } from "./pdf.js";
import { Viewer } from "./viewer3d.js";

header();
footer();

const $ = (sel) => document.querySelector(sel);
const token = location.hash.slice(1);
const date = (iso) => new Date(iso).toLocaleDateString("he-IL", { day: "numeric", month: "long", year: "numeric" });
let viewer, mode = "wood", doorsOpen = true, shared, options, materials;

function price(quote) {
  if (!quote.available) return `<p class="alert">המחיר לא זמין כרגע לעיצוב הזה.</p>`;
  return `<table class="spec">${quote.lines.map((l) => `<tr><th scope="row">${esc(l.label)}</th><td class="price">${money(l.amount, quote.currency)}</td></tr>`).join("")}
    ${quote.notes.map((n) => `<tr><th scope="row">${esc(n.label)}</th><td>${esc(n.text)}</td></tr>`).join("")}
    <tr><th scope="row">סה״כ ${quote.example ? `<span class="badge example">מחירים לדוגמה</span>` : ""}</th>
      <td class="price"><strong>${money(quote.total, quote.currency)}</strong></td></tr></table>`;
}

function draw() {
  viewer.update(shared.data, options.constraints, { mode, doorsOpen });
  document.querySelectorAll("[data-mode]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.mode === mode)));
  $("#doors-btn").textContent = doorsOpen ? "סגירת דלתות" : "פתיחת דלתות";
}

function inactive(message) {
  $("#share-head").innerHTML = `<h1>הקישור לא פעיל</h1><p class="alert" role="alert">${esc(message)}</p>
    <p>אפשר לבקש ממי ששלח אותו קישור חדש.</p>`;
}

async function start() {
  if (!/^[A-Za-z0-9_-]{20,100}$/.test(token)) return inactive("הקישור לא שלם. בדקו שהעתקתם את כולו.");
  try {
    [shared, options] = await Promise.all([api(`/shared/${encodeURIComponent(token)}`), api("/catalog/options")]);
  } catch (err) {
    return inactive(err.status === 404 ? "פג תוקפו של הקישור, או שמי ששלח אותו ביטל אותו." : err.message);
  }
  const who = shared.shared_by ? `${esc(shared.shared_by)} רוצה להראות לך עיצוב ארון` : "שיתפו איתך עיצוב ארון";
  $("#share-head").innerHTML = `<h1>${who}</h1><p class="muted">לצפייה בלבד. זו הגרסה העדכנית של העיצוב.</p>`;
  materials = Object.fromEntries(options.materials.map((m) => [m.code, m.name]));
  $("#spec").innerHTML = specTable(specRows(shared.data, materials));
  $("#price").innerHTML = price(shared.quote);
  $("#expiry").textContent = `הקישור בתוקף עד ${date(shared.expires_at)}.`;
  $("#cta").href = `designer.html?category=${shared.data.category === "walkin" ? "walkin" : "wardrobe"}`;
  $("#share-body").hidden = false;
  viewer = new Viewer($(".share-stage"), { onCellClick: () => {} });
  viewer.setMaterials(options.materials);
  draw();
  announce("העיצוב נטען");
}

document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-mode]");
  if (b && viewer) { mode = b.dataset.mode; draw(); }
});
$("#doors-btn").addEventListener("click", () => { doorsOpen = !doorsOpen; viewer?.setDoors(doorsOpen); draw(); });
$("#fit-btn").addEventListener("click", () => viewer?.fit());
$("#pdf-btn").addEventListener("click", async (e) => {
  if (!viewer) return;
  const btn = e.currentTarget;
  btn.disabled = true;
  btn.textContent = "מכינים את הקובץ…";
  try {
    await downloadDesignPdf({ data: shared.data, quote: shared.quote, materials, sharedBy: shared.shared_by,
      url: location.href, expiresAt: shared.expires_at, image: viewer.snapshot() });
    announce("קובץ ה-PDF ירד");
  } catch (err) { announce(err.message || "לא הצלחנו להכין את הקובץ"); }
  finally { btn.disabled = false; btn.textContent = "הורדה כקובץ PDF"; }
});
const KEYS = { ArrowLeft: { yaw: -0.15 }, ArrowRight: { yaw: 0.15 }, ArrowUp: { pitch: -0.1 }, ArrowDown: { pitch: 0.1 },
               "+": { zoom: 0.85 }, "=": { zoom: 0.85 }, "-": { zoom: 1.18 }, _: { zoom: 1.18 } };
$(".share-stage").addEventListener("keydown", (e) => {
  if (e.target !== e.currentTarget || !viewer) return;
  if (e.key === "0") { e.preventDefault(); return viewer.fit(); }
  if (KEYS[e.key]) { e.preventDefault(); viewer.nudge(KEYS[e.key]); }
});

start().catch((err) => inactive(err.message || "משהו השתבש. נסו לרענן את העמוד."));
