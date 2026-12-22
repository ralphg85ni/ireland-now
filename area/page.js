// Your area now: renders one area's cards (area/<id>/) or the list of all areas (area/).
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const $ = id => document.getElementById(id);
const AREA = document.body.dataset.area;
const ROOT = AREA ? "../../" : "../";
const WARN_API = "https://api.irelandnow.org/warnings";
const RANK = { yellow: 1, orange: 2, amber: 2, red: 3 };
const WORD = { yellow: "Yellow", orange: "Orange", amber: "Amber", red: "Red" };
const when = s => { const d = new Date(s); return isNaN(d) ? esc(s) : d.toLocaleString("en-IE", { weekday: "short", hour: "2-digit", minute: "2-digit", timeZone: "Europe/Dublin" }); };
const display = n => n === "Londonderry" ? "Derry/Londonderry" : n;

// ---------- one card ----------
function card(c) {
  if (c.missing) {
    return `<article class="card2 gap"><div class="t">${esc(c.title)}</div><p class="h">${esc(c.missing)}</p>
      ${c.link ? `<a class="go" href="${ROOT}${esc(c.link)}">${c.link.includes("data-gaps") ? "See data gaps →" : "Open the full page →"}</a>` : ""}</article>`;
  }
  return `<article class="card2 ${esc(c.severity || "none")}" id="card-${esc(c.id)}">
    <div class="t">${esc(c.title)}</div>
    ${c.value ? `<div class="v">${esc(c.value)}<small>${esc(c.unit || "")}</small></div>` : ""}
    <p class="h">${esc(c.headline)}</p>
    ${(c.detail || []).map(d => `<p class="d">${esc(d)}</p>`).join("")}
    ${c.link ? `<a class="go" href="${ROOT}${esc(c.link)}">Open the full page →</a>` : ""}
  </article>`;
}

// ---------- one note: context that isn't local enough for a card ----------
function note(c) {
  return `<li id="card-${esc(c.id)}"><span class="t">${esc(c.title)}</span> ${esc(c.headline)}` +
    (c.link ? ` <a href="${ROOT}${esc(c.link)}">More →</a>` : "") + `</li>`;
}

// ---------- live: weather warnings for the area's counties ----------
async function warningsCard(area) {
  const base = { id: "warnings", title: "Weather warnings", link: "tiles/warnings-now/" };
  try {
    const r = await fetch(WARN_API, { cache: "no-store" });
    if (!r.ok) throw new Error(r.status);
    const d = await r.json();
    const mine = d.warnings.filter(w => w.counties.some(c => area.counties.includes(c)))
      .sort((a, b) => (RANK[b.level] || 0) - (RANK[a.level] || 0));
    const who = area.jurisdiction === "NI" ? "the Met Office" : "Met Éireann";
    const src = d.sources[area.jurisdiction === "NI" ? "met-office" : "met-eireann"];
    if (!mine.length) {
      return { ...base, severity: "none", value: "None", unit: "in force",
        headline: src?.ok === false ? `Couldn't reach ${who} just now; check their website.` : `No weather warnings from ${who} for ${area.name} right now.`,
        detail: [`Checked ${when(d.generated_utc)}.`] };
    }
    const top = mine[0];
    return { ...base, severity: top.level === "red" ? "red" : (RANK[top.level] >= 2 ? "high" : "low"),
      value: WORD[top.level] || top.level, unit: mine.length > 1 ? `highest of ${mine.length} warnings` : "warning in force",
      headline: top.headline || `${WORD[top.level]} ${top.type} warning`,
      detail: mine.slice(0, 3).map(w => `${WORD[w.level]} ${String(w.type).toLowerCase().replace("-", " ")}: ` +
        (w.onset ? `${when(w.onset)} to ${when(w.expiry)}` : w.valid_text || `issued ${when(w.issued)}`)) };
  } catch (e) {
    return { ...base, missing: "Live warnings couldn't be loaded. Check Met Éireann or the Met Office." };
  }
}

// ---------- locator map ----------
async function locator(areaId, index) {
  try {
    const m = await fetch(`${ROOT}data/areas/map.json`).then(r => r.json());
    const ni = new Set(index.filter(a => a.jurisdiction === "NI").map(a => a.id));
    const svg = $("locator");
    svg.setAttribute("viewBox", `0 0 ${m.width} ${m.height}`);
    svg.innerHTML = Object.entries(m.paths).map(([id, d]) =>
      `<path d="${d}" class="${id === areaId ? "on" : ni.has(id) ? "ni" : ""}"><title>${esc(index.find(a => a.id === id)?.name || id)}</title></path>`).join("");
  } catch (e) { /* the map is decoration */ }
}

function picker(index, current) {
  const sel = $("pick");
  if (!sel) return;
  const opt = j => index.filter(a => a.jurisdiction === j).map(a => `<option value="${esc(a.id)}"${a.id === current ? " selected" : ""}>${esc(a.name)}</option>`).join("");
  sel.innerHTML = (current ? "" : `<option value="">Choose…</option>`) + `<optgroup label="Ireland">${opt("IE")}</optgroup><optgroup label="Northern Ireland">${opt("NI")}</optgroup>`;
  sel.addEventListener("change", () => { if (sel.value) location.href = `${ROOT}area/${sel.value}/`; });
}

async function areaPage() {
  const [d, ix] = await Promise.all([
    fetch(`${ROOT}data/areas/a/${AREA}.json`, { cache: "no-store" }).then(r => r.json()),
    fetch(`${ROOT}data/areas/index.json`, { cache: "no-store" }).then(r => r.json()),
  ]);
  const a = d.area;
  if (a.population) $("pop").textContent = ` · population ${a.population.toLocaleString("en-IE")} (${a.population_source})`;
  picker(ix.areas, AREA);
  locator(AREA, ix.areas);
  const render = groups => {
    // Full cards for what's local to the area; one-line notes underneath for context.
    $("groups").innerHTML = groups.map(g => {
      const full = g.cards.filter(c => !c.note), notes = g.cards.filter(c => c.note);
      return `<h2 class="group-title">${esc(g.title)}</h2><div class="cards">${full.map(card).join("")}</div>` +
        (notes.length ? `<ul class="notes">${notes.map(note).join("")}</ul>` : "");
    }).join("");
  };
  render(d.groups.map(g => ({ ...g, cards: g.cards.map(c => c.kind === "live" ? { ...c, headline: "Checking…" } : c) })));
  $("updated").textContent = `Built ${when(d.generated_utc)} from each page's latest data.`;
  const w = await warningsCard(a);
  render(d.groups.map(g => ({ ...g, cards: g.cards.map(c => c.id === "warnings" ? w : c) })));
  // Weekly narrative, when one has been written and approved for this area.
  try {
    const n = await fetch(`${ROOT}data/areas/narrative/${AREA}.json`, { cache: "no-store" }).then(r => r.ok ? r.json() : null);
    if (n && n.paragraphs?.length) {
      $("narrative-text").innerHTML = n.paragraphs.map(p => `<p>${esc(p)}</p>`).join("");
      $("narrative-note").textContent = n.note || "";
      $("narrative").hidden = false;
    }
  } catch (e) { /* optional */ }
}

async function listPage() {
  const ix = await fetch(`${ROOT}data/areas/index.json`, { cache: "no-store" }).then(r => r.json());
  picker(ix.areas, null);
  const list = j => ix.areas.filter(a => a.jurisdiction === j).map(a =>
    `<li><a href="${esc(a.id)}/">${esc(a.name)}</a>${a.flags.length ? `<span class="flag">${esc(a.flags[0].module)}: ${esc(a.flags[0].headline)}</span>` : ""}</li>`).join("");
  $("ie-list").innerHTML = list("IE");
  $("ni-list").innerHTML = list("NI");
}

(AREA ? areaPage() : listPage()).catch(() => {
  const g = $("groups") || $("ie-list");
  if (g) g.innerHTML = `<p class="note">This page couldn't be loaded just now. Try refreshing.</p>`;
});
