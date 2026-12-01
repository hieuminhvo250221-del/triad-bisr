// Steps through worked cases in the browser and prints the caption of every step (used to check CaseWalk).
import { chromium } from "playwright";

const BASE = process.env.SITE_URL || "http://localhost:4321/triad-bisr";
const ids = (process.argv[2] || "abcd,greedy,over-bound,dp").split(",");
const lang = process.env.LANG_PATH ?? "/";
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
const errors = [];
page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
await page.goto(BASE + lang + "#case-walk", { waitUntil: "networkidle" });
for (const id of ids) {
  await page.evaluate((h) => { location.hash = h; }, `case-walk?c=${id}&p=0`);
  await page.waitForTimeout(150);
  let n = 0;
  for (;;) {
    const cap = await page.locator(".ccaptxt").innerText();
    const prog = await page.locator(".cprog").innerText();
    const disabled = await page.locator(".cnext").isDisabled();
    console.log(`[${id}] ${prog}: ${cap}`);
    if (disabled || n++ > 20) break;
    await page.locator(".cnext").click();
  }
  const badge = await page.locator(".sbadge").innerText().catch(() => "");
  const enumRows = await page.locator(".cw-enum tbody tr").count();
  console.log(`[${id}] badge=${badge} hash=${await page.evaluate(() => location.hash)} enumRows=${enumRows}`);
}
console.log("console errors:", JSON.stringify(errors));
await browser.close();
