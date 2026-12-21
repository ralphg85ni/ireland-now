const LABEL = { IE: "Ireland", NI: "Northern Ireland" };

function tileCard(t) {
  const coverage = (t.coverage || [])
    .map(c => `<span class="pill ${c === "NI" ? "ni" : c === "IE" ? "ie" : ""}">${LABEL[c] || c}</span>`).join("");
  const status = t.status === "planned" ? `<span class="pill planned">Coming soon</span>` : "";
  const refresh = t.refresh ? `<span>${t.refresh}</span>` : "";
  const body = `
    <h3>${t.title}</h3>
    <p>${t.summary}</p>
    <div class="meta">${coverage}${status}${refresh}</div>`;
  return t.path && t.status !== "planned"
    ? `<a class="card" href="${t.path}">${body}</a>`
    : `<div class="card" aria-disabled="true">${body}</div>`;
}

fetch("tiles.json")
  .then(r => r.json())
  .then(cfg => {
    if (cfg.site && cfg.site.tagline) document.getElementById("tagline").textContent = cfg.site.tagline;
    // Live views are named "... now"; stories built on history get a plain descriptive name.
    const tiles = cfg.tiles.filter(t => t.kind !== "summary");
    const groups = cfg.groups || [{ id: null, title: "" }];
    document.getElementById("tiles").innerHTML = groups.map(g => {
      const inGroup = tiles.filter(t => !g.id || (t.group || "now") === g.id);
      if (!inGroup.length) return "";
      const head = g.title ? `<h2 class="group-title">${g.title}</h2>${g.intro ? `<p class="group-intro">${g.intro}</p>` : ""}` : "";
      return `<section>${head}<div class="grid">${inGroup.map(tileCard).join("")}</div></section>`;
    }).join("");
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
