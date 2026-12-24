const LABEL = { IE: "Ireland", NI: "Northern Ireland" };
let CATS = {};

function tileCard(t) {
  const coverage = (t.coverage || [])
    .map(c => `<span class="pill ${c === "NI" ? "ni" : c === "IE" ? "ie" : ""}">${LABEL[c] || c}</span>`).join("");
  const status = t.status === "planned" ? `<span class="pill planned">Coming soon</span>` : "";
  const refresh = t.refresh ? `<span>${t.refresh}</span>` : "";
  const cat = t.category ? `<span class="cat"><span class="sw" aria-hidden="true"></span>${CATS[t.category] || ""}</span>` : "";
  const body = `
    ${cat}
    <h3>${t.title}</h3>
    <p>${t.summary}</p>
    <p class="now" data-now="${t.id}" hidden></p>
    <div class="meta">${coverage}${status}${refresh}</div>`;
  return t.path && t.status !== "planned"
    ? `<a class="card cat-${t.category || "none"}" href="${t.path}">${body}</a>`
    : `<div class="card cat-${t.category || "none"}" aria-disabled="true">${body}</div>`;
}

const tilesReady = fetch("tiles.json")
  .then(r => r.json())
  .then(cfg => {
    if (cfg.site && cfg.site.tagline) document.getElementById("tagline").textContent = cfg.site.tagline;
    CATS = cfg.categories || {};
    // Live views are named "... now"; stories built on history get a plain descriptive name.
    const tiles = cfg.tiles.filter(t => t.kind !== "summary");
    const groups = cfg.groups || [{ id: null, title: "" }];
    document.getElementById("tiles").innerHTML = groups.map(g => {
      const inGroup = tiles.filter(t => !g.id || (t.group || "now") === g.id);
      if (!inGroup.length) return "";
      const head = g.title ? `<h2 class="group-title">${g.title}</h2>${g.intro ? `<p class="group-intro">${g.intro}</p>` : ""}` : "";
      return `<section>${head}<div class="grid">${inGroup.map(tileCard).join("")}</div></section>`;
    }).join("");
    return true;
  })
  .catch(() => {
    document.getElementById("tiles").innerHTML = `<p class="note">Couldn't load the tile list. Try refreshing.</p>`;
  });

// Data gaps: a summary across every tile, not a tile of its own.
fetch("data/data-gaps.json")
  .then(r => r.json())
  .then(g => {
    const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
    const both = g.rows.filter(r => r.ireland.status === "open" && r.northern_ireland.status === "open");
    const gaps = g.rows.filter(r => !both.includes(r));
    document.getElementById("gaps-summary").textContent =
      `Of the ${g.rows.length} datasets checked so far, ${both.length} ${both.length === 1 ? "is" : "are"} open on both sides of the border. ` +
      `${gaps.length === 1 ? "One isn't" : `${gaps.length} aren't`}:`;
    const side = c => c.status === "open" ? null : c.status;
    document.getElementById("gaps-list").innerHTML = gaps.map(r => {
      const where = side(r.northern_ireland) ? "Northern Ireland" : "Ireland";
      const status = side(r.northern_ireland) || side(r.ireland);
      return `<li><strong>${esc(r.topic)}</strong>: ${status === "partial" ? "only partly open" : "no open feed"} in ${where}</li>`;
    }).join("");
    document.getElementById("gaps").hidden = false;
  })
  .catch(() => {});

// This week on the island: the latest weekly summary, if there is one.
fetch("data/weekly/index.json", { cache: "no-store" })
  .then(r => r.json())
  .then(ix => {
    const w = ix.issues && ix.issues[0];
    if (!w) return;
    const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
    document.getElementById("week-when").textContent = w.title;
    document.getElementById("week-list").innerHTML = w.headlines.map(h => `<li>${esc(h)}</li>`).join("");
    document.getElementById("week").hidden = false;
  })
  .catch(() => {});

// Your area now: jump to any county or council.
fetch("data/areas/index.json", { cache: "no-store" })
  .then(r => r.json())
  .then(ix => {
    const sel = document.getElementById("area-pick");
    const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
    const opt = j => ix.areas.filter(a => a.jurisdiction === j).map(a => `<option value="${esc(a.id)}">${esc(a.name)}</option>`).join("");
    sel.innerHTML += `<optgroup label="Ireland">${opt("IE")}</optgroup><optgroup label="Northern Ireland">${opt("NI")}</optgroup>`;
    sel.addEventListener("change", () => { if (sel.value) location.href = `area/${sel.value}/`; });
  })
  .catch(() => {});

// Storm mode: while an orange/amber or red warning is in force anywhere, show a banner to the storm page.
const warningsNow = fetch("https://api.irelandnow.org/warnings", { cache: "no-store" })
  .then(r => r.ok ? r.json() : null)
  .catch(() => null);

warningsNow
  .then(d => {
    if (!d) return;
    const strong = d.warnings.filter(w => ["orange", "amber", "red"].includes(w.level));
    if (!strong.length) return;
    const redC = new Set(strong.filter(w => w.level === "red").flatMap(w => w.counties || []));
    const allC = new Set(strong.flatMap(w => w.counties || []));
    const red = redC.size > 0, more = [...allC].filter(c => !redC.has(c)).length;
    const named = strong.map(w => (w.headline || "").match(/Storm\s+([A-ZÁÉÍÓÚ][a-záéíóú]+)/)).find(Boolean);
    const b = document.getElementById("storm-banner");
    const cty = n => `${n} ${n === 1 ? "county" : "counties"}`;
    const lead = named ? `Storm ${named[1]}: ` : "";
    const what = red ? `red warnings for ${cty(redC.size)}${more ? `, orange or amber for ${more} more` : ""}. `
                     : `orange or amber warnings for ${cty(allC.size)}. `;
    b.textContent = lead + (lead ? what : what[0].toUpperCase() + what.slice(1)) +
      "See how this storm compares, with rivers, wind and trains →";
    b.classList.toggle("orange", !red);
    b.hidden = false;
  })
  .catch(() => {});

// What's happening now: one line on each live tile (data/hub/status.json, written by
// pipelines/hub_status.py every 15 minutes), plus Warnings and Storms from the live feed.
// Calm by default: a coloured dot only when something is notable, and a stale source says so.
function setNow(id, st) {
  const el = document.querySelector(`[data-now="${id}"]`);
  if (!el || !st) return;
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const label = st.tone === "stale" ? "Out of date" : "Now";
  el.className = `now ${st.tone || "none"}`;
  el.innerHTML = `<span class="dot" aria-hidden="true"></span><span class="when">${label}${st.at ? ` · ${esc(st.at)}` : ""}</span> ${esc(st.line)}`;
  el.hidden = false;
}

Promise.all([tilesReady, fetch("data/hub/status.json", { cache: "no-store" }).then(r => r.ok ? r.json() : null).catch(() => null)])
  .then(([ok, s]) => { if (ok && s) for (const [id, st] of Object.entries(s.tiles || {})) setNow(id, st); });

Promise.all([tilesReady, warningsNow]).then(([ok, d]) => {
  if (!ok || !d) return;
  const at = new Date(d.generated_utc || Date.now()).toLocaleTimeString("en-IE", { hour: "2-digit", minute: "2-digit", timeZone: "Europe/Dublin" });
  const n = { yellow: 0, orange: 0, red: 0 };
  for (const w of d.warnings) n[w.level === "amber" ? "orange" : w.level] = (n[w.level === "amber" ? "orange" : w.level] || 0) + 1;
  const total = d.warnings.length;
  const parts = [["red", n.red], ["orange or amber", n.orange], ["yellow", n.yellow]].filter(x => x[1]).map(([l, k]) => `${k} ${l}`);
  const down = Object.entries(d.sources || {}).filter(([, v]) => v && v.ok === false).map(([k]) => k === "met-office" ? "the Met Office" : "Met Éireann");
  setNow("warnings-now", {
    line: total ? (parts.length === 1 ? `${parts[0]} warning${total === 1 ? "" : "s"} in force.`
                 : `${total} warnings in force: ${parts.join(", ")}.`) : "No weather warnings in force anywhere on the island." +
      (down.length ? ` (Couldn't reach ${down.join(" or ")}.)` : ""),
    tone: n.red ? "alert" : n.orange ? "notable" : "none", at,
  });
  if (n.red || n.orange) setNow("storms", { line: "Orange or red warnings in force: see how this compares with past storms.", tone: n.red ? "alert" : "notable", at });
});
