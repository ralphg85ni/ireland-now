// The warnings service must never read a broken Met Office feed as "no warnings".
import assert from "node:assert";
import { readFileSync } from "node:fs";

const src = readFileSync(new URL("../workers/warnings/worker.js", import.meta.url), "utf8");
const { parseMetOffice } = await import("data:text/javascript," + encodeURIComponent(src));

const item = "<item><title>Yellow warning of wind affecting Northern Ireland</title><description>Antrim</description></item>";
const feed = `<rss><channel>${item}</channel></rss>`;
assert.equal(parseMetOffice(feed, new Date()).length, 1);
assert.equal(parseMetOffice("<rss><channel></channel></rss>", new Date()).length, 0);
for (const cut of [feed.slice(0, 40), feed.slice(0, -16), "<rss><channel>"]) {
  assert.throws(() => parseMetOffice(cut, new Date()), /incomplete/);
}
console.log("warnings worker: ok");
