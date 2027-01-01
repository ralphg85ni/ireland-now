// Browser check of the main pages.
//   node tests/browser.cjs http://localhost:8080      (a local build: no script errors)
//   node tests/browser.cjs https://irelandnow.org --live   (the live site: also shows real data)
// Fails on any uncaught script error or sideways scrolling at phone width, and (live) on pages stuck loading or showing a load error,
// or missing their key content.
const { chromium } = require("playwright");

const base = (process.argv[2] || "http://localhost:8080").replace(/\/$/, "");
const live = process.argv.includes("--live");
const STUCK = /couldn't be loaded|Loading…|Checking for warnings…/;

// path, a selector that must exist, [live only] a minimum count of that selector,
// and "live" where the selector needs live data that a build from the repo may not have yet
// (a new source has no data in git until its first daily archive)
const PAGES = [
  ["/", "#tiles .card", 12],         // the weekly summary and data gaps have their own sections
  ["/tiles/carbon-now/", "main, .wrap"],
  ["/tiles/wasted-wind/", "main, .wrap"],
  ["/tiles/trains-now/", "main, .wrap"],
  ["/tiles/air-now/", "main, .wrap"],
  ["/tiles/ev-now/", "#counties tbody tr", 20, "live"],
  ["/tiles/buses-now/", "#counties thead tr", 1, "live"],   // rows depend on how many buses are out
  ["/tiles/bikes-now/", "#stations tbody tr", 5, "live"],
  ["/tiles/rivers-now/", "main, .wrap"],
  ["/tiles/warnings-now/", "main, .wrap"],
  ["/tiles/storms/", "#table tbody tr", 15],
  ["/tiles/last-month/", "#stations tbody tr", 9],
  ["/tiles/fewer-children/", "main, .wrap"],
  ["/tiles/this-week/", "main, .wrap"],
  ["/tiles/data-gaps/", "main, .wrap"],
  ["/checks/", "#rows tbody tr", 10],
  ["/status/", "#sources tbody tr", 6],
  ["/status/", "#datasets tbody tr", 7],
  ["/status/", "#references li", 20],
  ["/area/", "main, .wrap"],
  ["/area/cork/", ".card, .cards > *", 3],
  ["/area/belfast/", ".card, .cards > *", 2],
  ["/about/", "main, .wrap"],
  ["/privacy/", "main, .wrap"],
];

(async () => {
const browser = await chromium.launch();
let failures = 0;
for (const [path, wanted, min, needsLive] of PAGES) {
  const sel = needsLive && !live ? "main, .wrap" : wanted;
  const page = await browser.newPage({ viewport: { width: 1100, height: 900 } });
  const errors = [];
  page.on("pageerror", e => errors.push(`script error: ${e.message}`));
  await page.route(/goatcounter|gc\.zgo\.at/, r => r.abort());       // don't count test visits
  try {
    const res = await page.goto(base + path, { waitUntil: "load", timeout: 30000 });
    if (!res || res.status() >= 400) errors.push(`HTTP ${res ? res.status() : "no response"}`);
    await page.waitForTimeout(live ? 4000 : 1500);
    const n = await page.locator(sel).count();
    if (!n) errors.push(`nothing matches ${sel}`);
    if (live) {
      if (min && n < min) errors.push(`only ${n} × ${sel}, expected at least ${min}`);
      const text = await page.locator("body").innerText();
      const stuck = text.match(STUCK);
      if (stuck) errors.push(`page still shows "${stuck[0]}"`);
      if (path === "/") {
        const now = await page.locator(".card .now:not([hidden])").count();
        if (now < 3) errors.push(`only ${now} live tiles show a "now" line`);
      }
    }
    // phone first: no page should scroll sideways on a narrow screen
    await page.setViewportSize({ width: 360, height: 800 });
    await page.waitForTimeout(300);
    const wide = await page.evaluate(() => {
      const w = document.documentElement.clientWidth;
      if (document.documentElement.scrollWidth <= w + 1) return null;
      const el = [...document.querySelectorAll("body *")].find(e => e.getBoundingClientRect().right > w + 1);
      const name = el ? el.tagName.toLowerCase() + (el.id ? "#" + el.id : el.className ? "." + String(el.className).split(" ")[0] : "") : "?";
      return `${document.documentElement.scrollWidth}px wide at ${w}px (first: ${name})`;
    });
    if (wide) errors.push(`scrolls sideways on a phone: ${wide}`);
  } catch (e) {
    errors.push(`didn't load: ${e.message.split("\n")[0]}`);
  }
  console.log(`${errors.length ? "FAIL" : "ok  "} ${path}${errors.length ? "\n     " + errors.join("\n     ") : ""}`);
  failures += errors.length ? 1 : 0;
  await page.close();
}
await browser.close();
console.log(`${PAGES.length - failures} of ${PAGES.length} pages passed`);
process.exit(failures ? 1 : 0);
})();
