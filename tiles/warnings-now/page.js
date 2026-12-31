// Warnings now: reads https://api.irelandnow.org/warnings (a Cloudflare Worker that checks
// Met Éireann and the Met Office every minute) and refreshes every two minutes.
const API = "https://api.irelandnow.org/warnings";
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
// Links come from the feeds: only ever link to an ordinary https page.
const safe = (url, fallback) => /^https:\/\//i.test(url || "") ? url : fallback;
const $ = id => document.getElementById(id);
const RANK = { yellow: 1, orange: 2, amber: 2, red: 3 };
const WORD = { yellow: "Yellow", orange: "Orange", amber: "Amber", red: "Red" };

// A tile map: [label, county as the warning services name it, column, row, NI?]
const COUNTIES = [
  ["Don", "Donegal", 2, 0], ["Der", "Londonderry", 3, 0, 1], ["Ant", "Antrim", 4, 0, 1],
  ["Sli", "Sligo", 1, 1], ["Fer", "Fermanagh", 2, 1, 1], ["Tyr", "Tyrone", 3, 1, 1], ["Arm", "Armagh", 4, 1, 1], ["Dow", "Down", 5, 1, 1],
  ["May", "Mayo", 0, 2], ["Ros", "Roscommon", 1, 2], ["Lei", "Leitrim", 2, 2], ["Cav", "Cavan", 3, 2], ["Mon", "Monaghan", 4, 2], ["Lou", "Louth", 5, 2],
  ["Gal", "Galway", 1, 3], ["Lon", "Longford", 2, 3], ["Wme", "Westmeath", 3, 3], ["Mea", "Meath", 4, 3], ["Dub", "Dublin", 5, 3],
  ["Cla", "Clare", 1, 4], ["Off", "Offaly", 2, 4], ["Lao", "Laois", 3, 4], ["Kid", "Kildare", 4, 4], ["Wic", "Wicklow", 5, 4],
  ["Lim", "Limerick", 1, 5], ["Tip", "Tipperary", 2, 5], ["Kik", "Kilkenny", 3, 5], ["Car", "Carlow", 4, 5], ["Wex", "Wexford", 5, 5],
  ["Ker", "Kerry", 1, 6], ["Cor", "Cork", 2, 6], ["Wat", "Waterford", 3, 6],
];
const display = n => n === "Londonderry" ? "Derry/Londonderry" : n;

const when = s => {
  if (!s) return "";
  const d = new Date(s);
  return isNaN(d) ? esc(s) : d.toLocaleString("en-IE", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Europe/Dublin" });
};

// Met Éireann's description is HTML; show its text unaltered, keeping paragraphs and list items.
function meText(html) {
  const doc = new DOMParser().parseFromString(html || "", "text/html");
  const out = [];
  doc.body.querySelectorAll("p, li").forEach(n => {
    const t = n.textContent.replace(/\u00a0/g, " ").trim();
    if (t && !n.querySelector("li")) out.push([n.tagName, t]);
  });
  let html2 = "", inList = false;
  for (const [tag, t] of out) {
    if (tag === "LI" && !inList) { html2 += "<ul>"; inList = true; }
    if (tag !== "LI" && inList) { html2 += "</ul>"; inList = false; }
    html2 += tag === "LI" ? `<li>${esc(t)}</li>` : `<p>${esc(t)}</p>`;
  }
  return html2 + (inList ? "</ul>" : "");
}

function card(w) {
  const word = WORD[w.level] || w.level;
  if (w.source === "met-eireann") {
    return `<article class="warn ${esc(w.level)}">
      <h3><span class="badge ${esc(w.level)}">${esc(word)}</span>${esc(w.headline)}</h3>
      <div class="meta">Valid ${when(w.onset)} to ${when(w.expiry)} · Issued ${when(w.updated || w.issued)}${w.marine ? " · Includes sea areas" : ""}</div>
      ${meText(w.description_html)}
    </article>`;
  }
  return `<article class="warn ${esc(w.level)}">
    <h3><span class="badge ${esc(w.level)}">${esc(word)}</span>${esc(w.headline)}</h3>
    <div class="meta">Issued ${when(w.issued)}</div>
    <p>${esc(w.description_text)}</p>
    <p><a href="${esc(safe(w.link, "https://weather.metoffice.gov.uk/warnings-and-advice/uk-warnings"))}">Full warning on the Met Office website →</a></p>
  </article>`;
}

function draw(d) {
  const worst = {};
  for (const w of d.warnings) for (const c of w.counties) if ((RANK[w.level] || 0) > (RANK[worst[c]] || 0)) worst[c] = w.level;
  const grid = Array.from({ length: 7 * 6 }, () => "<div></div>");
  for (const [lab, name, col, row, ni] of COUNTIES) {
    const lv = worst[name];
    grid[row * 6 + col] = `<div class="c ${ni ? "ni" : ""} ${lv || ""}" title="${esc(display(name))}${lv ? ": " + WORD[lv] + " warning" : ": no warning"}">${lab}${lv ? `<b>${WORD[lv][0]}</b>` : ""}</div>`;
  }
  $("map").innerHTML = grid.join("");

  const me = d.warnings.filter(w => w.source === "met-eireann"), mo = d.warnings.filter(w => w.source === "met-office");
  const byRank = (a, b) => (RANK[b.level] || 0) - (RANK[a.level] || 0);
  const empty = (key, who) => d.sources[key]?.ok === false
    ? `<p class="none">Couldn't reach ${who} just now. <a href="${esc(safe(d.links[key], "../../"))}">Check their website</a>.</p>`
    : `<p class="none">No ${who} warnings in force.</p>`;
  $("me").innerHTML = me.length ? me.sort(byRank).map(card).join("") : empty("met-eireann", "Met Éireann");
  $("mo").innerHTML = mo.length ? mo.sort(byRank).map(card).join("") : empty("met-office", "Met Office");

  const warned = Object.keys(worst), niW = warned.filter(c => COUNTIES.find(x => x[1] === c)?.[4]).length;
  const top = Object.values(worst).sort((a, b) => RANK[b] - RANK[a])[0];
  $("summary").textContent = !warned.length
    ? (d.sources["met-eireann"].ok && d.sources["met-office"].ok ? "No weather warnings in force anywhere on the island." : "No warnings found, but one of the services couldn't be reached. Check its website.")
    : `${d.warnings.length} warning${d.warnings.length === 1 ? "" : "s"} in force, covering ${warned.length} of 32 counties (${warned.length - niW} in Ireland, ${niW} in Northern Ireland). Highest level: ${WORD[top].toLowerCase()}.`;
  const stale = Object.values(d.sources).some(s => s.stale);
  $("checked").textContent = `Checked ${when(d.generated_utc)}${stale ? ". One service didn't answer, so its last copy from the past few minutes is shown." : ""}. This page refreshes itself every two minutes.`;
}

function fail() {
  $("summary").textContent = "The warnings couldn't be loaded just now.";
  $("checked").innerHTML = `Check <a href="https://www.met.ie/warnings">Met Éireann</a> and the <a href="https://weather.metoffice.gov.uk/warnings-and-advice/uk-warnings">Met Office</a> directly.`;
}

async function load() {
  try {
    const r = await fetch(API, { cache: "no-store" });
    if (!r.ok) throw new Error(r.status);
    draw(await r.json());
  } catch (e) { fail(); }
}

$("year").textContent = new Date().getFullYear();
load();
setInterval(() => { if (!document.hidden) load(); }, 120000);
document.addEventListener("visibilitychange", () => { if (!document.hidden) load(); });
