// The warnings service must never read a broken Met Office feed as "no warnings".
import assert from "node:assert";
import { readFileSync } from "node:fs";

const src = readFileSync(new URL("../workers/warnings/worker.js", import.meta.url), "utf8");
const { parseMetOffice, mergeRepeats } = await import("data:text/javascript," + encodeURIComponent(src));

const item = "<item><title>Yellow warning of wind affecting Northern Ireland</title><description>Antrim</description></item>";
const feed = `<rss><channel>${item}</channel></rss>`;
assert.equal(parseMetOffice(feed, new Date()).length, 1);
assert.equal(parseMetOffice("<rss><channel></channel></rss>", new Date()).length, 0);
for (const cut of [feed.slice(0, 40), feed.slice(0, -16), "<rss><channel>"]) {
  assert.throws(() => parseMetOffice(cut, new Date()), /incomplete/);
}
const w = { source: "met-eireann", level: "yellow", headline: "Snow", description_html: "<p>x</p>", onset: "a", expiry: "b",
            updated: "2026-12-31T10:00:00Z", counties: ["Cork"], marine: false };
const merged = mergeRepeats([w, { ...w, id: 2, updated: "2026-12-31T10:50:00Z", counties: ["Cork", "Limerick"] }]);
assert.equal(merged.length, 1);
assert.deepEqual(merged[0].counties, ["Cork", "Limerick"]);
assert.equal(merged[0].updated, "2026-12-31T10:50:00Z");
for (const other of [{ level: "orange" }, { expiry: "c" }, { description_html: "<p>y</p>" }, { source: "met-office" }]) {
  assert.equal(mergeRepeats([w, { ...w, ...other }]).length, 2);
}
console.log("warnings worker: ok");
