// PDF of a design to send with (or instead of) the share link. Each page is drawn on a canvas, which shapes
// Hebrew and right-to-left text correctly, and placed in the PDF as an image; the share link gets a clickable
// area on top. The PDF is a snapshot: unlike the link it does not follow later changes, and it says so.
import { money, specRows } from "./ui.js";

// Pinned build with a Subresource Integrity hash, loaded only when someone asks for a PDF.
const JSPDF = "https://cdn.jsdelivr.net/npm/jspdf@2.5.2/dist/jspdf.umd.min.js";
const JSPDF_SRI = "sha384-en/ztfPSRkGfME4KIm05joYXynqzUgbsG5nMrj/xEFAHXkeZfO3yMK8QQ+mP7p1/";

function loadJsPdf() {
  if (window.jspdf?.jsPDF) return Promise.resolve(window.jspdf.jsPDF);
  return new Promise((resolve, reject) => {
    const s = document.createElement("script");
    Object.assign(s, { src: JSPDF, integrity: JSPDF_SRI, crossOrigin: "anonymous",
      onload: () => resolve(window.jspdf.jsPDF), onerror: () => reject(new Error("לא הצלחנו לטעון את רכיב ה-PDF. נסו שוב.")) });
    document.head.append(s);
  });
}

// A4 at 150 dpi. Printed colours: always the light theme, whatever the screen uses.
const W = 1240, H = 1754, PAD = 84, RIGHT = W - PAD;
const C = { ink: "#1f1d1a", mut: "#665f55", ln: "#e2dacd", gr: "#2f5d50", stage: "#f1ece4", oak: "#8f5f2a", on: "#ffffff" };
const FONT = (size, weight = 400) => `${weight} ${size}px Heebo, Arial, sans-serif`;
const date = (d) => new Date(d).toLocaleDateString("he-IL", { day: "numeric", month: "long", year: "numeric" });

function wrap(g, text, width) {
  const words = String(text).split(/\s+/), lines = [];
  let line = "";
  for (const w of words) {
    const next = line ? `${line} ${w}` : w;
    if (line && g.measureText(next).width > width) { lines.push(line); line = w; } else line = next;
  }
  if (line) lines.push(line);
  return lines.length ? lines : [""];
}

// Crops the 3D snapshot to the wardrobe, so it fills its box instead of floating in empty stage.
async function cropped(src) {
  const img = new Image();
  img.src = src;
  await img.decode();
  const c = Object.assign(document.createElement("canvas"), { width: img.width, height: img.height });
  const g = c.getContext("2d", { willReadFrequently: true });
  g.drawImage(img, 0, 0);
  const { data } = g.getImageData(0, 0, c.width, c.height);
  const [r0, g0, b0] = [data[0], data[1], data[2]];  // a corner is always background
  let x0 = c.width, y0 = c.height, x1 = -1, y1 = -1;
  for (let y = 0; y < c.height; y += 2) for (let x = 0; x < c.width; x += 2) {
    const i = (y * c.width + x) * 4;
    if (Math.abs(data[i] - r0) + Math.abs(data[i + 1] - g0) + Math.abs(data[i + 2] - b0) > 24) {
      if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
    }
  }
  if (x1 < 0) return img;
  const m = Math.round(Math.max(x1 - x0, y1 - y0) * 0.08);
  [x0, y0] = [Math.max(0, x0 - m), Math.max(0, y0 - m)];
  [x1, y1] = [Math.min(c.width, x1 + m), Math.min(c.height, y1 + m)];
  const out = Object.assign(document.createElement("canvas"), { width: x1 - x0, height: y1 - y0 });
  out.getContext("2d").drawImage(c, x0, y0, x1 - x0, y1 - y0, 0, 0, x1 - x0, y1 - y0);
  return out;
}

/** Draws the pages. Returns [{ canvas, links: [{ x, y, w, h, url }] }] in canvas pixels. */
async function draw({ data, quote, materials, sharedBy, url, expiresAt, image }) {
  await Promise.all([document.fonts.load(FONT(20)), document.fonts.load(FONT(20, 700))]).catch(() => {});
  const pages = [];
  let g, y;
  const page = () => {
    const canvas = Object.assign(document.createElement("canvas"), { width: W, height: H });
    g = canvas.getContext("2d");
    g.fillStyle = "#fff";
    g.fillRect(0, 0, W, H);
    pages.push({ canvas, links: [] });
    y = PAD;
  };
  const text = (t, x, yy, { size = 22, weight = 400, color = C.ink, align = "right", dir = "rtl" } = {}) => {
    g.font = FONT(size, weight);
    g.fillStyle = color;
    g.textAlign = align;
    g.direction = dir;
    g.fillText(t, x, yy);
  };

  // Spec on the right, price on the left: two columns of label/value rows.
  const GAP = 48, COL = (W - 2 * PAD - GAP) / 2, LABEL = 236, LINE = 30;
  const spec = specRows(data, materials);
  const price = quote?.available
    ? [...quote.lines.map((l) => [l.label, money(l.amount, quote.currency)]), ...quote.notes.map((n) => [n.label, n.text]),
       [quote.example ? "סה״כ (מחירים לדוגמה)" : "סה״כ", money(quote.total, quote.currency)]]
    : [["מחיר", "לא זמין כרגע לעיצוב הזה"]];
  const layout = (list, boldLast) => list.map(([k, v], i) => {
    const bold = boldLast && i === list.length - 1;
    g.font = FONT(22, bold ? 700 : 400);
    const kl = wrap(g, k, LABEL - 30), vl = wrap(g, v, COL - LABEL - 8);
    return { kl, vl, bold, h: Math.max(kl.length, vl.length) * LINE + 22 };
  });
  const column = (rows, title, right) => {
    let yy = y;
    text(title, right, yy + 30, { size: 30, weight: 700 });
    yy += 48;
    g.fillStyle = C.ln; g.fillRect(right - COL, yy, COL, 2);
    rows.forEach(({ kl, vl, bold, h }) => {
      kl.forEach((l, j) => text(l, right, yy + 36 + j * LINE, { color: C.mut, weight: bold ? 700 : 400 }));
      vl.forEach((l, j) => text(l, right - LABEL, yy + 36 + j * LINE, { weight: bold ? 700 : 500, size: bold ? 26 : 22 }));
      yy += h;
      g.fillStyle = C.ln; g.fillRect(right - COL, yy, COL, 2);
    });
    return yy;
  };

  page();
  g.fillStyle = C.gr;
  g.fillRect(0, 0, W, 130);
  text("הנגריה", RIGHT, 84, { size: 46, weight: 700, color: C.on });
  text(`נוצר ב-${date(Date.now())}`, PAD, 84, { size: 22, color: C.on, align: "left" });
  y = 130 + 76;
  text(sharedBy ? `${sharedBy} רוצה להראות לך עיצוב ארון` : "עיצוב ארון", RIGHT, y, { size: 46, weight: 700 });
  y += 30;

  const specRowsL = layout(spec, false), priceRowsL = layout(price, quote?.available);
  const colsH = 50 + Math.max(...[specRowsL, priceRowsL].map((r) => r.reduce((a, b) => a + b.h, 0)));
  const linkH = url ? 190 : 0;
  // The picture takes what is left on the page, within limits; very long specs move the tables to page 2.
  const boxH = Math.max(320, Math.min(640, H - PAD - y - 40 - colsH - linkH - 40));
  if (image) {
    const img = await cropped(image);
    const boxW = W - 2 * PAD;
    g.fillStyle = C.stage;
    g.beginPath();
    g.roundRect(PAD, y, boxW, boxH, 18);
    g.fill();
    const s = Math.min((boxW - 40) / img.width, (boxH - 40) / img.height);
    g.drawImage(img, PAD + (boxW - img.width * s) / 2, y + (boxH - img.height * s) / 2, img.width * s, img.height * s);
    y += boxH + 34;
    text("התצוגה להמחשה בלבד, לא שרטוט ייצור", RIGHT, y, { size: 19, color: C.mut });
    y += 26;
  }
  if (y + colsH > H - PAD) page();
  y = Math.max(column(specRowsL, "מפרט", RIGHT), column(priceRowsL, "מחיר", RIGHT - COL - GAP));

  // The link, so the PDF always leads back to the live design.
  if (url) {
    if (y + linkH > H - PAD) page();
    y += 40;
    g.fillStyle = "#e3eee8";
    g.beginPath();
    g.roundRect(PAD, y, W - 2 * PAD, 150, 14);
    g.fill();
    text("לצפייה בגרסה העדכנית של העיצוב:", RIGHT - 24, y + 46, { size: 26, weight: 700, color: C.gr });
    g.font = FONT(19);
    let shown = url;
    while (g.measureText(shown).width > W - 2 * PAD - 48 && shown.length > 20) shown = shown.slice(0, -2);
    if (shown !== url) shown = `${shown.slice(0, -1)}…`;
    text(shown, PAD + 24, y + 88, { size: 19, color: C.gr, align: "left", dir: "ltr" });
    pages.at(-1).links.push({ x: PAD, y, w: W - 2 * PAD, h: 150, url });
    if (expiresAt) text(`הקישור בתוקף עד ${date(expiresAt)}. הקובץ הזה לא מתעדכן כשמשנים את העיצוב.`, RIGHT - 24, y + 128, { size: 20, color: C.mut });
  }
  return pages;
}

/** Builds the PDF and downloads it. */
export async function downloadDesignPdf(design) {
  const [jsPDF, pages] = await Promise.all([loadJsPdf(), draw(design)]);
  const doc = new jsPDF({ unit: "pt", format: "a4", compress: true });
  const pw = doc.internal.pageSize.getWidth(), ph = doc.internal.pageSize.getHeight(), k = pw / W;
  pages.forEach(({ canvas, links }, i) => {
    if (i) doc.addPage();
    doc.addImage(canvas.toDataURL("image/jpeg", 0.9), "JPEG", 0, 0, pw, ph);
    links.forEach((l) => doc.link(l.x * k, l.y * k, l.w * k, l.h * k, { url: l.url }));
  });
  doc.setProperties({ title: "עיצוב ארון · הנגריה" });
  doc.save("עיצוב-ארון-הנגריה.pdf");
}
