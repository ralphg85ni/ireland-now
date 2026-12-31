// Ireland Now warnings API: Cloudflare Worker (free plan) at https://api.irelandnow.org/warnings
//
// Why a Worker: the Met Office licence for its warnings requires republished copies to be near
// real time (on average under 5 minutes behind, never more than 10). The static site refreshes
// every 15 minutes, so instead each visitor's browser asks this Worker, which reads both
// services' feeds at most once a minute.
//
// Sources
//   Met Éireann  https://www.met.ie/Open_Data/json/warning_IRELAND.json
//                Met Éireann open data licence (CC BY 4.0, plus: warnings shown unaltered and kept up to date)
//   Met Office   https://weather.metoffice.gov.uk/public/data/PWSCache/WarningsRSS/Region/ni
//                NSWWS Open Licence: credit "Met Office Weather Warnings", Crown copyright line,
//                show the time of issue, link to the Met Office warnings page, near real time.
//
// Robustness: answers are cached for 60 seconds. If a source fails, the last good copy is used
// for up to 7 minutes (flagged as such); after that the source is reported as unavailable, so a
// stale Met Office warning is never shown past the licence's 10-minute limit.

const ME_URL = "https://www.met.ie/Open_Data/json/warning_IRELAND.json";
const MO_URL = "https://weather.metoffice.gov.uk/public/data/PWSCache/WarningsRSS/Region/ni";
const MO_PAGE = "https://weather.metoffice.gov.uk/warnings-and-advice/uk-warnings";
const ME_PAGE = "https://www.met.ie/warnings";
const ALLOWED_ORIGINS = ["https://irelandnow.org", "https://www.irelandnow.org"];
const FRESH_SECONDS = 60;
const LAST_GOOD_MAX_SECONDS = 7 * 60;   // + 60 s cache + 60 s browser cache stays under 10 minutes
const UA = "ireland-now warnings (+https://irelandnow.org)";

// Met Éireann region codes (FIPS 10-4) to counties. Other codes are sea areas.
const ME_COUNTIES = {
  EI01: "Carlow", EI02: "Cavan", EI03: "Clare", EI04: "Cork", EI06: "Donegal", EI07: "Dublin",
  EI10: "Galway", EI11: "Kerry", EI12: "Kildare", EI13: "Kilkenny", EI14: "Leitrim", EI15: "Laois",
  EI16: "Limerick", EI18: "Longford", EI19: "Louth", EI20: "Mayo", EI21: "Meath", EI22: "Monaghan",
  EI23: "Offaly", EI24: "Roscommon", EI25: "Sligo", EI26: "Tipperary", EI27: "Waterford",
  EI29: "Westmeath", EI30: "Wexford", EI31: "Wicklow",
};
const NI_COUNTIES = ["Antrim", "Armagh", "Down", "Fermanagh", "Londonderry", "Tyrone"];

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const origin = request.headers.get("Origin") || "";
    const cors = {
      "Access-Control-Allow-Origin": ALLOWED_ORIGINS.includes(origin) ? origin : ALLOWED_ORIGINS[0],
      "Vary": "Origin",
    };
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: { ...cors, "Access-Control-Allow-Methods": "GET", "Access-Control-Max-Age": "86400" } });
    }
    if (request.method !== "GET" || url.pathname.replace(/\/$/, "") !== "/warnings") {
      return new Response("Not found", { status: 404, headers: cors });
    }
    const body = await warnings(ctx);
    return new Response(JSON.stringify(body), {
      headers: {
        ...cors,
        "Content-Type": "application/json; charset=utf-8",
        "Cache-Control": `public, max-age=${FRESH_SECONDS}`,
        "X-Content-Type-Options": "nosniff",
      },
    });
  },
};

// ---------------------------------------------------------------- caching
const cacheKey = name => new Request(`https://api.irelandnow.org/__cache/${name}`);

async function cached(name) {
  try {
    const hit = await caches.default.match(cacheKey(name));
    return hit ? await hit.json() : null;
  } catch { return null; }
}

function store(ctx, name, value, seconds) {
  try {
    const res = new Response(JSON.stringify(value), { headers: { "Cache-Control": `public, max-age=${seconds}` } });
    ctx.waitUntil(caches.default.put(cacheKey(name), res));
  } catch { /* cache is best-effort */ }
}

async function warnings(ctx) {
  const fresh = await cached("answer");
  if (fresh) return fresh;
  const now = new Date();
  const [me, mo] = await Promise.all([
    source(ctx, "met-eireann", () => getText(ME_URL).then(t => parseMetEireann(JSON.parse(t), now)), now),
    source(ctx, "met-office", () => getText(MO_URL).then(t => parseMetOffice(t, now)), now),
  ]);
  const answer = {
    generated_utc: now.toISOString(),
    sources: { "met-eireann": me.status, "met-office": mo.status },
    warnings: mergeRepeats([...me.warnings, ...mo.warnings]),
    links: { "met-eireann": ME_PAGE, "met-office": MO_PAGE },
  };
  store(ctx, "answer", answer, FRESH_SECONDS);
  return answer;
}

// A feed can list the same warning more than once. Entries that read the same (service, level,
// headline, wording and valid times) become one, covering all their counties; the text isn't changed.
export function mergeRepeats(list) {
  const seen = new Map();
  for (const w of list) {
    const key = JSON.stringify([w.source, w.level, w.headline, w.description_html, w.description_text,
                                w.onset, w.expiry, w.valid_text]);
    const first = seen.get(key);
    if (!first) { seen.set(key, w); continue; }
    const newer = Date.parse(w.updated || w.issued) > Date.parse(first.updated || first.issued) ? w : first;
    seen.set(key, { ...newer, counties: [...new Set([...first.counties, ...w.counties])],
                    ...("marine" in first ? { marine: first.marine || w.marine } : {}) });
  }
  return [...seen.values()];
}

// One source: live if possible, else its last good copy if young enough, else unavailable.
async function source(ctx, name, load, now) {
  try {
    const warnings = await load();
    store(ctx, `good-${name}`, { at: now.toISOString(), warnings }, LAST_GOOD_MAX_SECONDS);
    return { warnings, status: { ok: true, fetched_utc: now.toISOString() } };
  } catch (e) {
    const last = await cached(`good-${name}`);
    const age = last ? (now.getTime() - Date.parse(last.at)) / 1000 : Infinity;
    if (last && age <= LAST_GOOD_MAX_SECONDS) {
      return { warnings: last.warnings, status: { ok: true, stale: true, fetched_utc: last.at, error: String(e).slice(0, 120) } };
    }
    return { warnings: [], status: { ok: false, error: String(e).slice(0, 120) } };
  }
}

async function getText(url) {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), 8000);
  try {
    const r = await fetch(url, { headers: { "User-Agent": UA }, signal: ctl.signal, cf: { cacheTtl: 30 } });
    if (!r.ok) throw new Error(`${url} answered ${r.status}`);
    return await r.text();
  } finally {
    clearTimeout(timer);
  }
}

// ---------------------------------------------------------------- Met Éireann
export function parseMetEireann(list, now) {
  if (!Array.isArray(list)) throw new Error("Met Éireann: unexpected format");
  return list
    .filter(w => !w.expiry || new Date(w.expiry) > now)
    .map(w => {
      const codes = w.regions || [];
      return {
        source: "met-eireann",
        id: w.capId || String(w.id),
        level: String(w.level || "").toLowerCase(),          // yellow, orange, red
        type: w.type || "",
        headline: w.headline || "",
        description_html: w.description || "",               // shown unaltered (sanitised in the page)
        status: w.status || "",
        severity: w.severity || "",
        issued: w.issued || null,
        updated: w.updated || null,
        onset: w.onset || null,
        expiry: w.expiry || null,
        counties: codes.map(c => ME_COUNTIES[c]).filter(Boolean),
        marine: codes.some(c => !ME_COUNTIES[c]),
        link: ME_PAGE,
      };
    });
}

// ---------------------------------------------------------------- Met Office (RSS)
const decode = s => s
  .replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, "$1")
  .replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;|&apos;/g, "'")
  .replace(/&amp;/g, "&").trim();
const tag = (xml, name) => { const m = xml.match(new RegExp(`<${name}[^>]*>([\\s\\S]*?)</${name}>`, "i")); return m ? decode(m[1]) : ""; };

export function parseMetOffice(xml, now) {
  if (!/<rss|<channel/i.test(xml)) throw new Error("Met Office: unexpected format");
  // A cut-off download must not read as "no warnings": the feed has to reach its closing tag.
  if (!/<\/(rss|channel)>/i.test(xml)) throw new Error("Met Office: incomplete feed");
  const items = [...xml.matchAll(/<item\b[^>]*>([\s\S]*?)<\/item>/gi)].map(m => m[1]);
  return items.map(it => {
    const title = tag(it, "title");
    const description = tag(it, "description");
    const level = (title.match(/\b(yellow|amber|red)\b/i) || [])[1]?.toLowerCase() || "";
    const type = (title.match(/warning of (.+?) affecting/i) || [])[1] || "";
    const named = NI_COUNTIES.filter(c => new RegExp(`\\b${c}\\b`, "i").test(description));
    const valid = description.match(/valid from (\d{4}) (\w{3} \d{1,2} \w{3}) to (\d{4}) (\w{3} \d{1,2} \w{3})/i);
    return {
      source: "met-office",
      id: tag(it, "guid") || title,
      level,                                                   // yellow, amber, red
      type,
      headline: title,                                         // shown unaltered
      description_text: description,                           // shown unaltered
      issued: tag(it, "pubDate") || null,
      valid_text: valid ? `${valid[1]} ${valid[2]} to ${valid[3]} ${valid[4]}` : "",
      counties: named.length ? named : NI_COUNTIES,
      link: tag(it, "link") || MO_PAGE,
    };
  }).filter(w => w.level);
}
