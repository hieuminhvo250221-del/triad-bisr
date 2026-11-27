// One PNG per section[id] for / and /vi/ at desktop (1440x900) and mobile (390x844), plus report.json
// (console errors, page overflow, images without alt, external links).
//   node scripts/screens_sections.mjs   (preview server must be running; SITE_URL overrides the base)
import { chromium } from "playwright";
import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const BASE = process.env.SITE_URL || "http://localhost:4321/triad-bisr";
const OUT = fileURLToPath(new URL("../.screens/sections/", import.meta.url));
rmSync(OUT, { recursive: true, force: true });
mkdirSync(OUT, { recursive: true });

const views = [
  ["en", "/", "d", 1440, 900],
  ["en", "/", "m", 390, 844],
  ["vi", "/vi/", "d", 1440, 900],
  ["vi", "/vi/", "m", 390, 844],
];
const report = { consoleErrors: [], overflow: {}, imagesWithoutAlt: [], externalLinks: {}, files: [] };

const browser = await chromium.launch();
for (const [lang, path, kind, w, h] of views) {
  const page = await browser.newPage({ viewport: { width: w, height: h } });
  const tag = `${lang}-${kind}`;
  page.on("pageerror", (e) => report.consoleErrors.push(`${tag} pageerror: ${e.message}`));
  page.on("console", (m) => {
    if (m.type() === "error") report.consoleErrors.push(`${tag} console.error: ${m.text()}`);
  });
  await page.goto(BASE + path, { waitUntil: "networkidle" });
  // the sticky header would cover parts of element screenshots
  await page.addStyleTag({ content: ".site-header { position: static !important; }" });
  await page.evaluate(async () => {
    const step = innerHeight * 0.8;
    for (let y = 0; y < document.body.scrollHeight; y += step) {
      scrollTo(0, y);
      await new Promise((r) => setTimeout(r, 50));
    }
    scrollTo(0, 0);
  });
  await page.waitForFunction(() => [...document.images].every((i) => i.complete && i.naturalWidth > 0));
  report.overflow[tag] = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  for (const src of await page.evaluate(() => [...document.images].filter((i) => !i.hasAttribute("alt")).map((i) => i.src))) {
    report.imagesWithoutAlt.push(`${tag} ${src}`);
  }
  report.externalLinks[tag] = await page.evaluate(() =>
    [...document.querySelectorAll("a[href]")].map((a) => a.href).filter((u) => new URL(u).origin !== location.origin));
  const ids = await page.evaluate(() => [...document.querySelectorAll("section[id]")].map((s) => s.id));
  let n = 0;
  for (const id of ids) {
    n += 1;
    const file = `${tag}-${String(n).padStart(2, "0")}-${id}.png`;
    await page.locator(`section[id="${id}"]`).screenshot({ path: OUT + file });
    report.files.push(file);
  }
  console.log(`${tag}: ${ids.length} sections`);
  await page.close();
}
await browser.close();
writeFileSync(OUT + "report.json", JSON.stringify(report, null, 1));
console.log(`wrote ${report.files.length} PNGs and report.json; overflow ${JSON.stringify(report.overflow)}`);
