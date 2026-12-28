// This week on the island: shows the latest weekly issue, or the one named in ?week=2026-W51.
const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const $ = id => document.getElementById(id);
const valid = w => /^\d{4}-W\d{2}$/.test(w || "");

async function show(index, week) {
  const issues = index.issues;
  const i = Math.max(0, issues.findIndex(x => x.week === week));
  const meta = issues[i];
  const issue = await fetch(`../../data/weekly/${meta.week}.json`, { cache: "no-store" }).then(r => r.json());
  $("when").textContent = issue.title;
  const newer = issues[i - 1], older = issues[i + 1];
  $("pager").innerHTML = (older ? `<a href="?week=${esc(older.week)}">← Week before</a>` : "") + (newer ? `<a href="?week=${esc(newer.week)}">Next week →</a>` : "");
  $("sections").innerHTML = issue.sections.map(s => `
    <section class="sec">
      <div class="kicker">${esc(s.title)}</div>
      <h2>${esc(s.headline)}</h2>
      ${s.lines.map(l => `<p>${esc(l)}</p>`).join("")}
      <a class="open" href="../../${esc(s.tile)}">Open the live page →</a>
    </section>`).join("");
  // Narrative, if one was written, checked and approved for this week.
  $("narrative").hidden = true;
  try {
    const n = await fetch(`../../data/weekly/${meta.week}-narrative.json`, { cache: "no-store" }).then(r => r.ok ? r.json() : null);
    if (n && n.paragraphs?.length) {
      $("narrative-text").innerHTML = n.paragraphs.map(p => `<p>${esc(p)}</p>`).join("") +
        (n.correction ? `<p class="note"><strong>Correction:</strong> ${esc(n.correction)}</p>` : "");
      $("narrative").hidden = false;
    }
  } catch (e) { /* optional */ }
  const miss = issue.not_included || [];
  $("missing").textContent = miss.length ? `Not in this issue: ${miss.join(", ")}. Their records didn't cover enough of the week yet.` : "";
  $("archive").innerHTML = issues.map(x => `<li class="${x.week === meta.week ? "on" : ""}"><a href="?week=${esc(x.week)}">${esc(x.title)}</a><span>${esc(x.headlines.join(" · "))}</span></li>`).join("");
}

fetch("../../data/weekly/index.json", { cache: "no-store" }).then(r => r.json()).then(index => {
  if (!index.issues?.length) throw new Error("no issues");
  const w = new URLSearchParams(location.search).get("week");
  return show(index, valid(w) ? w : index.issues[0].week);
}).catch(() => {
  $("sections").innerHTML = `<p class="note">The first issue appears on Monday morning.</p>`;
});
