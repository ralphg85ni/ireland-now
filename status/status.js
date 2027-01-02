// Status: data/status.json (pipelines/status.py, every run) plus two live checks from the browser:
// how old that file is (has the site stopped publishing?) and whether the warnings API answers.
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const when = iso => new Date(iso).toLocaleString("en-IE", { weekday: "short", hour: "2-digit", minute: "2-digit", timeZone: "Europe/Dublin" });
const ago = h => h < 1 ? `${Math.round(h * 60)} min ago` : h < 48 ? `${h.toFixed(1).replace(/\.0$/, "")} h ago` : `${Math.round(h / 24)} days ago`;
const LABEL = { ok: "Up to date", stale: "Out of date", failed: "Failed", unknown: "Unknown" };

function row(r) {
  const limit = r.limit_h < 1 ? `${Math.round(r.limit_h * 60)} min` : `${r.limit_h} h`;
  const newest = r.newest_utc ? `${when(r.newest_utc)}<br><small>${ago(r.age_h)}, limit ${limit}</small>` : "–";
  return `<tr><td><a href="../${esc(r.page)}">${esc(r.name)}</a>${r.note ? `<br><small>${esc(r.note)}</small>` : ""}</td>
    <td><span class="st ${esc(r.state)}">${LABEL[r.state] || esc(r.state)}</span></td><td>${newest}</td><td>${availability(r)}</td><td>${esc(r.provider)}</td></tr>`;
}

function availability(r) {
  const a = r.availability;
  if (!a) return "–";
  const parts = Object.entries(a.parts || {}).map(([k, v]) => `${esc(k)} ${v}%`).join("<br>");
  return `${a.pct}%<br><small>since ${date(a.since)}${parts ? `<br>${parts}` : ""}</small>`;
}

const date = d => new Date(d).toLocaleDateString("en-IE", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
function dataset(r) {
  return `<tr><td><a href="../${esc(r.page)}">${esc(r.name)}</a><br><small>${esc(r.schedule)}</small></td>
    <td><span class="st ${r.overdue ? "stale" : "ok"}">${r.overdue ? "Overdue" : "On time"}</span></td>
    <td>${esc(r.latest || r.note || "–")}${r.checked ? `<br><small>last fetched ${date(r.checked)}</small>` : ""}</td></tr>`;
}

async function warningsRow() {
  const r = { name: "Weather warnings (live)", page: "tiles/warnings-now/", provider: "Met Éireann and the Met Office", limit_h: 10 / 60 };
  try {
    const res = await fetch("https://api.irelandnow.org/warnings", { cache: "no-store" });
    const d = await res.json();
    const down = Object.entries(d.sources || {}).filter(([, v]) => v && v.ok === false).map(([k]) => k === "met-office" ? "the Met Office" : "Met Éireann");
    return { ...r, state: down.length ? "stale" : "ok", newest_utc: d.generated_utc, age_h: (Date.now() - Date.parse(d.generated_utc)) / 36e5,
             note: down.length ? `couldn't reach ${down.join(" or ")}` : "" };
  } catch (e) {
    return { ...r, state: "failed", note: "the warnings service didn't answer" };
  }
}

async function init() {
  let s;
  try { s = await (await fetch("../data/status.json", { cache: "no-store" })).json(); }
  catch (e) { $("summary").innerHTML = "<p>The status file couldn't be loaded. Try refreshing.</p>"; return; }
  const rows = [...s.sources, { ...await warningsRow(), availability: s.warnings_availability }];
  const age = (Date.now() - Date.parse(s.generated_utc)) / 36e5;
  const bad = rows.filter(r => r.state !== "ok");
  const sitestale = age > 1;
  $("summary").className = "summary" + (bad.length || sitestale ? " bad" : "");
  $("summary").innerHTML = `<p class="big">${sitestale ? `The site hasn't updated since ${when(s.generated_utc)}.`
      : bad.length ? `${rows.length - bad.length} of ${rows.length} sources up to date.` : `All ${rows.length} sources up to date.`}</p>
    <p>Last updated ${when(s.generated_utc)} (${ago(age)})${s.run && s.run.url ? ` by <a href="${esc(s.run.url)}">this run</a>` : ""}.${bad.length ? ` Out of date: ${bad.map(r => esc(r.name)).join(", ")}.` : ""}</p>`;
  $("sources").querySelector("tbody").innerHTML = rows.map(row).join("");
  $("datasets").querySelector("tbody").innerHTML = (s.datasets || []).map(dataset).join("");
  $("references").innerHTML = (s.references || []).map(g => `<h3>${esc(g.group)}</h3><ul class="refs">${g.sources.map(x =>
    `<li><strong>${esc(x.data)}</strong>: <a href="${esc(x.url)}" rel="noopener">${esc(x.provider)}</a>. ${esc(x.licence.replace(/\.$/, ""))}. <small>Used on: ${esc(x.pages)}.</small></li>`).join("")}</ul>`).join("");
}
init();
